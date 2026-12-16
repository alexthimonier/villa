// Command-line bridge for winding-gap models. All TIFXYZ I/O stays in VC Reader.
#include <vc_reader/tifxyz.hpp>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string_view>

namespace tx = vcr::tifxyz;
static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);

template <class T> T number(std::string_view value) {
    T result;
    auto end = value.data() + value.size();
    auto parsed = std::from_chars(value.data(), end, result);
    if (parsed.ec != std::errc{} || parsed.ptr != end || !(result > 0) || !std::isfinite(result))
        throw std::invalid_argument("expected a positive, finite number");
    return result;
}

int main(int argc, char **argv) try {
    if (argc == 3 && std::string_view(argv[1]) == "read") {
        const auto surface = tx::read(argv[2]);
        if (surface.rows() > INT32_MAX || surface.cols() > INT32_MAX)
            throw std::overflow_error("TIFXYZ shape exceeds int32");
        const std::int32_t shape[]{std::int32_t(surface.rows()), std::int32_t(surface.cols())};
        std::cout.write(reinterpret_cast<const char *>(shape), sizeof(shape));
        std::cout.write(reinterpret_cast<const char *>(surface.xyz().data()),
                        surface.xyz().size() * sizeof(float));
        if (!std::cout.flush())
            throw std::runtime_error("could not write XYZ stream");
    } else if (argc == 6 && std::string_view(argv[1]) == "write") {
        const int rows = number<int>(argv[3]), cols = number<int>(argv[4]);
        const double step = number<double>(argv[5]);
        if (rows < 2 || cols < 2 || !std::isfinite(1.0 / step))
            throw std::invalid_argument("expected a grid of at least 2 x 2 and a valid step");
        const auto n = std::uint64_t(rows) * cols;
        if (n > std::numeric_limits<std::streamsize>::max() / (3 * sizeof(float)))
            throw std::overflow_error("grid is too large");
        std::vector<float> xyz(n * 3);
        if (!std::cin.read(reinterpret_cast<char *>(xyz.data()), xyz.size() * sizeof(float)))
            throw std::runtime_error("short XYZ stream");
        if (std::cin.peek() != std::char_traits<char>::eof())
            throw std::runtime_error("trailing bytes in XYZ stream");
        tx::Metadata metadata;
        metadata.scale = {1.0 / step, 1.0 / step};
        metadata.extra = {
            {"type", "seg"},
            {"description", "Experimental winding guide. Surface and recto unverified."}};
        tx::Surface surface(rows, cols, std::move(xyz), {}, std::move(metadata));
        tx::WriteOptions settings;
        settings.tile.reset();
        tx::write(argv[2], surface, settings);
    } else {
        throw std::invalid_argument("mesh read PATH | mesh write NEW_PATH ROWS COLS STEP");
    }
    return 0;
} catch (const std::exception &e) {
    std::cerr << "mesh: " << e.what() << '\n';
    return 1;
}
