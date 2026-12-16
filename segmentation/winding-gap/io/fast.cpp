#include <vc_reader/array.hpp>
#include <vc_reader/zarr.hpp>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <vector>
#include <cstdlib>
int main(int argc, char **argv) try {
    if (argc < 6)
        throw std::invalid_argument("source layer cache jobs mode");
    vcr::zarr::OpenOptions options;
    options.cacheDirs = {argv[3]};
    options.compressCache = true;
    options.offline = std::getenv("OFFLINE_CT") != nullptr;
    options.cacheWrites = !options.offline;
    options.threads = 6;
    options.connections = 6;
    options.memoryCache = std::make_shared<vcr::MemoryCache>(384 * 1024 * 1024);
    auto vol = vcr::zarr::openPyramidLevel(argv[1], std::stoi(argv[2]), options);
    if (vol.meta.dtype != "|u1")
        throw std::runtime_error(vol.meta.dtype);
    std::ifstream jobs(argv[4]);
    std::string prefix;
    bool seen = false;
    while (std::getline(jobs, prefix)) {
        if (prefix.empty())
            continue;
        seen = true;
        std::ifstream in(prefix + ".xyz", std::ios::binary);
        in.exceptions(std::ios::badbit);
        if (!in)
            throw std::runtime_error(prefix);
        std::ofstream out(prefix + argv[5], std::ios::binary);
        std::vector<float> xyz(3 * 65536), values(65536);
        std::vector<double> zyx(xyz.size());
        size_t count = 0;
        while (in.read((char *)xyz.data(), xyz.size() * 4) || in.gcount()) {
            if (in.gcount() % 12)
                throw std::runtime_error("invalid XYZ size");
            const auto n = in.gcount() / 12;
            for (int j = 0; j < n; ++j)
                for (int k = 0; k < 3; ++k)
                    zyx[3 * j + k] = vol.placement.fromLevel0(k, xyz[3 * j + 2 - k]);
            vol.array->sample_linear(zyx.data(), n, vol.meta.type, false, values.data());
            if (!out.write((char *)values.data(), 4 * n))
                throw std::runtime_error(prefix);
            count += n;
        }
        out.close();
        if (!out || !count)
            throw std::runtime_error("write error or empty set");
        std::cerr << prefix << " " << count << " samples\n";
    }
    vol.close();
    if (!seen)
        throw std::runtime_error("no jobs");
    return 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 1;
}
