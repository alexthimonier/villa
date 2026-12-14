#include "vc_object_store/objects/GeometryIngest.hpp"
#include "vc_object_store/objects/GeometryExport.hpp"
#include <iostream>
#include <fstream>
namespace fs=std::filesystem;
using namespace vc::objects;
using Json=nlohmann::json;

int main(int argc, char** argv) try {
    if(argc!=3) return 2;
    const fs::path inputs=argv[1],out=argv[2];
    fs::create_directories(out);
    auto src=prepareGeometrySource("surface",inputs/"fill.tifxyz");
    const auto id=src.at(0).object.uuid;
    auto summary=Json::parse(std::ifstream(inputs/"fill.tifxyz"/"meta.json")).at("inpaint_support");
    OpenOptions options;options.author="Inpaint test";options.history=HistoryMode::On;
    auto store=ObjectStore::create(out/"test.vcobj",options);
    {
        auto write=store.write();
        ingestGeometryBatch(store,write,std::move(src),Json{{"volume_uuid","20250804134230"},{"scale_factor",1}}.dump());
        write.commit();
    }
    const auto pin=exportGeometry(store,id,out/"original");
    auto data=prepareGeometrySource("surface",inputs/"fill.tifxyz").at(0);
    for(auto& a:data.geometry.arrays) if(a.name=="inpaint_support"){
        auto it=std::find_if(a.bytes.begin(),a.bytes.end(),[](auto n){return n!=0;});
        if(it==a.bytes.end()) throw std::runtime_error("no flags");
        *it=0;
    }
    {
        auto write=store.write();
        store.putGeometry(write,id,data.geometry,store.currentGeometry(write,id)->uuid);
        store.setMeta(write,id,"inpaint_support","null");
        write.commit();
    }
    exportGeometry(store,id,out/"edited");
    exportGeometry(store,id,out/"retained",pin);
    for(auto key:{"original","edited","retained"}){
        auto meta=Json::parse(std::ifstream(out/key/"meta.json"));
        std::cout << key << " " << meta.value("inpaint_support",Json(nullptr)) << std::endl;
    }
} catch(const std::exception& e){ std::cerr << e.what() << std::endl; return 1;}
