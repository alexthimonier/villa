// Exercise vc-inpaint-trust's own acceptance gate with and without a pre-fill trace.
// The optional sampler audits each trilinear footprint on this local Zarr v2 cache.
#include "vc/core/util/InpaintSecondOpinion.hpp"
#include "vc/core/util/QuadSurface.hpp"
#include <vc_reader/tifxyz.hpp>
#include <fstream>
#include <iostream>
#include <set>
#include <cmath>

namespace fs=std::filesystem;
namespace so=vc::core::util::second_opinion;
using Json=nlohmann::json;

struct Coverage final : so::ZarrSampler {
    using so::ZarrSampler::ZarrSampler;
    std::set<std::array<int,3>> blocks;
    std::size_t count=0;
    void sample(const std::vector<cv::Vec3d>& xyz, std::vector<float>& values) override {
        for(auto p:xyz) {
            for(int d=0;d<8;++d) {
                std::array<int,3> idx;
                for(int i=0;i<3;++i) idx[i]=(int(std::floor(p[2-i]))+((d>>i)&1))/192;
                blocks.insert(idx);
            }
        }
        count+=xyz.size();
        ZarrSampler::sample(xyz,values);
    }
    Json proof() const {
        Json q=Json::array();
        for(auto [z,y,x]:blocks) {
            auto path=fs::path(location())/"0"/std::to_string(z)/std::to_string(y)/std::to_string(x);
            if(!fs::is_regular_file(path)||fs::file_size(path)!=192*192*192)
                throw std::runtime_error("incomplete prediction cache at "+path.string());
            q.push_back({z,y,x});
        }
        return {{"samples",count},{"chunks",q}};
    }
};

int main(int argc, char** argv) try {
    if (argc<3||argc>4) throw std::invalid_argument("probe fill prefill [PHerc800-prediction]");
    const fs::path fill=argv[1], original=argv[2];
    auto surface=load_quad_from_tifxyz(fill);
    const cv::Mat_<cv::Vec3f> points=surface->rawPoints().clone();
    const auto pre=load_quad_from_tifxyz(original)->rawPoints().clone();
    if(points.size()!=pre.size()) throw std::runtime_error("different grids");
    const std::string key="inpaint_support";
    const auto names=surface->channelNames();
    if(std::find(names.begin(),names.end(),"inpaint_support_tracer")!=names.end())
        throw std::runtime_error("unexpected overlay");
    const cv::Mat channel=std::find(names.begin(),names.end(),key)!=names.end() ?
        surface->channel(key,SURF_CHANNEL_NORESIZE) : cv::Mat();
    auto meta=vcr::tifxyz::readMetadata(fill.string()).document();
    cv::Mat_<uint8_t> added(points.size(), uint8_t(0));
    for (int r=0;r<points.rows;++r)
        for (int c=0;c<points.cols;++c)
            added(r,c)=pre(r,c)[0]==-1.0f && points(r,c)[0]!=-1.0f;
    const auto a=so::checkSupportFlags(points,channel,key,meta);
    const auto b=so::checkSupportFlags(points,channel,key,meta,added);
    Json result={{"plain",a.status},{"original",b.status},{"details",b.details},{"added",cv::countNonZero(added)},
                 {"fingerprint",so::fingerprint(added,points)}};
    if (argc==4 && a.used()) {
        auto spec=Json::parse(std::ifstream(fs::path(argv[3])/"0"/".zarray"));
        if (spec.at("chunks")!=Json::array({192,192,192}) || !spec.at("compressor").is_null() ||
            spec.at("dtype")!="|u1" || spec.at("dimension_separator")!="/")
            throw std::runtime_error("unexpected local cache layout");
        Coverage sampler(argv[3]);
        auto scored=so::secondOpinion(points,cv::Mat_<uint8_t>(channel>0),cv::Mat_<uint8_t>(channel),sampler);
        result["coverage"]=sampler.proof();
        result["report"]=so::trustReport(scored,points,argv[3]);
    }
    std::cout<<result.dump()<<"\n";
} catch (const std::exception& e) {std::cerr<<e.what()<<"\n";return 1;}
