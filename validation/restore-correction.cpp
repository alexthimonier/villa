#include "vc_object_store/objects/GeometryIngest.hpp"
#include "vc_object_store/objects/GeometryExport.hpp"
#include <iostream>
namespace fs=std::filesystem;
using namespace vc::objects;
int main(int argc, char** argv) try {
    if(argc!=2) return 2;
    const fs::path d(argv[1]);
    auto original=prepareGeometrySource("surface",d/"masked");
    auto corrected=prepareGeometrySource("surface",d/"saved");
    const auto id=original.at(0).object.uuid;
    OpenOptions options;options.author="restore test";options.history=HistoryMode::On;
    auto store=ObjectStore::create(d/"restore.vcobj",options);
    {
        auto write=store.write();
        ingestGeometryBatch(store,write,std::move(original));
        write.commit();
    }
    const auto previous=exportGeometry(store,id,d/"before");
    {
        auto write=store.write(RecordSelection{{id,previous}});
        store.putGeometry(write,id,corrected.at(0).geometry,store.currentGeometry(write,id)->uuid);
        write.commit();
    }
    const auto edited=exportGeometry(store,id,d/"edited");
    {
        auto write=store.write(RecordSelection{{id,edited}});
        store.restoreObject(write,id,previous);
        write.commit();
    }
    exportGeometry(store,id,d/"restored");
    exportGeometry(store,id,d/"retained",edited);
    std::cout << "Restored pre-correction geometry and exported the edited revision" << std::endl;
} catch(const std::exception& e){ std::cerr << e.what() << std::endl; return 1;}
