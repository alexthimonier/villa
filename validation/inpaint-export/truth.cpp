// Public score_pkg.py convention for one interior PHerc. 800 hole.
// Verify positions against the released holes.npy separately.
#include "vc/core/util/QuadSurface.hpp"
#include <opencv2/imgcodecs.hpp>
#include <nlohmann/json.hpp>
#include <iostream>

int main(int argc,char** argv) try {
    if(argc!=4)throw std::runtime_error("truth UNPUNCHED_TIFXYZ FILL_TIFXYZ TRUST_FOLDER");
    auto original=load_quad_from_tifxyz(argv[1])->rawPoints().clone();
    auto fill=load_quad_from_tifxyz(argv[2])->rawPoints().clone();
    auto trust=cv::imread((std::filesystem::path(argv[3])/"inpaint_trust.tif").string(),cv::IMREAD_UNCHANGED);
    if(original.size()!=fill.size()||original.size()!=trust.size()||trust.type()!=CV_8U)throw std::runtime_error("grid mismatch");
    nlohmann::json result=nlohmann::json::array();
    auto point=[&](int y,int x) {
        if(y<0||x<0||y>=original.rows||x>=original.cols||original(y,x)[0]==-1)throw std::runtime_error("missing neighbor");
        return cv::Vec3d(original(y,x));
    };
    for(int y=0;y<original.rows;++y) for(int x=0;x<original.cols;++x) {
        int label=trust.at<uchar>(y,x);
        if(label==0)continue;
        if(fill(y,x)[0]==-1)throw std::runtime_error("missing fill");
        const auto dx=point(y,x+1)-point(y,x-1),dy=point(y+1,x)-point(y-1,x);
        auto n=dx.cross(dy);
        if(!(cv::norm(n)>0))throw std::runtime_error("invalid normal");
        double e=std::abs((cv::Vec3d(fill(y,x))-point(y,x)).dot(n/cv::norm(n)));
        result.push_back({y,x,label,e});
    }
    std::cout<<result.dump()<<"\n";
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
