#include "vc_object_store/objects/GeometryIngest.hpp"
#include "vc_object_store/objects/GeometryExport.hpp"
#include <iostream>
#include <fstream>
namespace fs=std::filesystem;
using namespace vc::objects;
using Json=nlohmann::json;

int main(int argc,char** argv) try {
    if(argc!=4) return 2;
    const fs::path inputs=argv[1],out=argv[2];
    fs::create_directories(out);
    auto src=prepareGeometrySource("surface",inputs/"zero");
    const auto id=src.at(0).object.uuid;
    auto raster=[&](auto& geometry) -> auto& {
        for(auto& a:geometry.arrays) if(a.name=="inpaint_support") return a;
        throw std::runtime_error("missing support");
    };
    const auto zero=raster(src.at(0).geometry);
    OpenOptions options;options.author="Inpaint test";options.history=HistoryMode::On;
    auto store=ObjectStore::create(out/"test.vcobj",options);
    {
        auto write=store.write();
        ingestGeometryBatch(store,write,std::move(src),Json{{"volume_uuid",argv[3]},{"scale_factor",1}}.dump());
        write.commit();
    }
    auto output=[&](std::string name,std::optional<ObjectVersion> pin={}){
        const auto sel=exportGeometry(store,id,out/name,pin);
        auto m=Json::parse(std::ifstream(out/name/"meta.json"));
        std::cout << name << "   " << m.value("inpaint_support",Json(nullptr)) << std::endl;
        return sel;
    };
    auto initial=output("initial");
    auto save=[&](const std::string& name){
        auto next=prepareGeometrySource("surface",inputs/name).at(0);
        auto summary=Json::parse(std::ifstream(inputs/name/"meta.json")).at("inpaint_support");
        if(name=="withheld") next.geometry.arrays.push_back(zero);
        auto write=store.write();
        store.putGeometry(write,id,next.geometry,store.currentGeometry(write,id)->uuid);
        store.setMeta(write,id,"inpaint_support",summary.dump());
        write.commit();
        return output(name);
    };
    auto scored=save("scored");
    auto withheld=save("withheld");
    {
        auto write=store.write();
        store.setMeta(write,id,"inpaint_support","null");
        write.commit();
    }
    output("cleared");
    output("previous-score",scored);
    output("previous-withheld",withheld);
    output("previous-import",initial);
} catch(const std::exception& e){ std::cerr << e.what() << std::endl; return 1;}
