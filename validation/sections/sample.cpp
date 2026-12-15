#include <vc_reader/array.hpp>
#include <vc_reader/zarr.hpp>
#include <fstream>
#include <iostream>
#include <memory>
#include <vector>

// Input rows are float32 XYZ positions, in level-0 voxels. Output is float32 intensity.
int main(int argc, char **argv) try {
    if (argc < 3) return 2;
    vcr::zarr::OpenOptions options;
    options.memoryCache = std::make_shared<vcr::MemoryCache>(384 * 1024 * 1024);
    auto vol = vcr::zarr::openPyramidLevel(argv[1], 0, options);
    if (vol.meta.dtype != "|u1") throw std::invalid_argument(vol.meta.dtype);
    for (int i = 2; i < argc; ++i) {
        const std::string prefix=argv[i];
        std::ifstream in(prefix+".xyz",std::ios::binary);
        in.exceptions(std::ios::badbit);
        if (!in) throw std::runtime_error(prefix);
        std::ofstream out(prefix+".f32",std::ios::binary);
        std::vector<float> xyz(3*65536), values(65536);
        std::vector<double> zyx(xyz.size());
        size_t count = 0;
        while (in.read((char*)xyz.data(), xyz.size()*4) || in.gcount()) {
            if (in.gcount()%12) throw std::runtime_error("invalid XYZ size");
            const auto n = in.gcount()/12;
            for (int j=0; j<n; ++j) for (int k=0;k<3;++k)
                zyx[3*j+k] = vol.placement.fromLevel0(k, xyz[3*j+2-k]);
            vol.array->sample_linear(zyx.data(),n,vol.meta.type,false,values.data());
            if (!out.write((char*)values.data(),4*n)) throw std::runtime_error(prefix);
            count+=n;
        }
        std::cerr << prefix << " " << count << " CT samples\n";
    }
    return 0;
} catch(const std::exception& e){ std::cerr << e.what() << "\n";return 1;}
