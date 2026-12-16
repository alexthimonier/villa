// Compare decoded pixels even when libtiff compression differs across platforms.
#include <opencv2/core.hpp>
#include <opencv2/imgcodecs.hpp>
#include <nlohmann/json.hpp>
#include <filesystem>
#include <iostream>

int main(int argc,char** argv) try {
    if(argc!=3)throw std::runtime_error("rasters REF_FOLDER NEW_FOLDER");
    nlohmann::json result;
    for(std::string key:{"trust","risk","drift","drift_status"}) {
        const auto read=[&](int arg) {
            const auto path=std::filesystem::path(argv[arg])/("inpaint_"+key+".tif");
            auto image=cv::imread(path.string(),cv::IMREAD_UNCHANGED);
            if(image.empty()||image.channels()!=1||!cv::checkRange(image))throw std::runtime_error("invalid raster "+key);
            return image;
        };
        auto a=read(1), b=read(2);
        if(a.size()!=b.size()||a.type()!=b.type())throw std::runtime_error("incompatible rasters "+key);
        auto &r=result[key];
        r["pixels"]=a.total();
        r["different"]=cv::countNonZero(a!=b);
        r["max_abs"]=cv::norm(a,b,cv::NORM_INF);
        if(key=="trust") {
            if(a.type()!=CV_8U)throw std::runtime_error("unexpected trust depth");
            for(int y=0;y<a.rows;++y)for(int x=0;x<a.cols;++x){
                int first=a.at<uchar>(y,x),second=b.at<uchar>(y,x);
                if(first==0&&second==0)continue;
                auto& n=r["transitions"][std::to_string(first)+"->"+std::to_string(second)];
                n=n.is_null()?1:n.get<int>()+1;
            }
        }
    }
    std::cout<<result.dump(2)<<"\n";
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
