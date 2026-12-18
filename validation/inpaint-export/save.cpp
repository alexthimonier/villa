// Replay a real tracer fill as a checked geometry update on the imported mesh.
// Each path goes through native ingest and export; never touch existing stores.
#include "vc_object_store/objects/GeometryIngest.hpp"
#include "vc_object_store/objects/GeometryExport.hpp"
#include <fstream>
#include <iostream>

namespace fs=std::filesystem;
using namespace vc::objects;
using Json=nlohmann::json;

int main(int argc, char **argv) try {
    if (argc!=6) throw std::invalid_argument("save punched fill UUID coordinate_scale NEW_DIRECTORY");
    const fs::path origin=argv[1], filled=argv[2], out=argv[5];
    if (!fs::create_directories(out)) throw std::runtime_error("choose a fresh output directory");
    const SourceIngestOptions admission{.uuidNamespace="7d73b68a-ee25-4c65-856e-41d772e319c3"};
    auto initial=prepareGeometrySource("surface",origin,{},admission);
    const auto id=initial.at(0).object.uuid;
    auto next=prepareGeometrySource("surface",filled,{},admission);
    auto summary=Json::parse(std::ifstream(filled/"meta.json")).at("inpaint_support");
    const auto context=Json{{"volume_uuid",argv[3]},{"scale_factor",std::stod(argv[4])}}.dump();
    OpenOptions options;
    options.author="Export interoperability replay";
    options.history=HistoryMode::On;
    auto db=ObjectStore::create(out/"session.vcobj",options);
    {
        auto write=db.write();
        ingestGeometryBatch(db,write,std::move(initial),context);
        write.commit();
    }
    const auto imported=exportGeometry(db,id,out/"punched");
    {
        auto write=db.write();
        db.putGeometry(write,id,next.at(0).geometry,db.currentGeometry(write,id)->uuid);
        // This is a second import into the same object. Preserve its identity,
        // but only admit fill run data, never answer labels or local paths.
        auto record=db.objectByUuid(write,id).value();
        auto metadata=Json::parse(record.meta);
        const auto& fill=next.at(0);
        const auto& source=metadata.at("source");
        Json run={{"max_gen",fill.source.at("max_gen")},{"elapsed_time_s",fill.source.at("elapsed_time_s")}};
        for (const char* key : {"uuid_derivation","prep_coordinate_factor"})
            if (source.contains(key)) run[key]=source.at(key);
        metadata["source"]=std::move(run);
        record.name=fill.object.name;
        record.meta=metadata.dump();
        db.upsertObject(write,record);
        db.setMeta(write,id,"inpaint_support",summary.dump());
        write.commit();
    }
    const auto score=exportGeometry(db,id,out/"scored");
    {
        auto write=db.write();
        db.setMeta(write,id,"inpaint_support","null");
        write.commit();
    }
    exportGeometry(db,id,out/"cleared");
    if (exportGeometry(db,id,out/"retained",score)!=score ||
        exportGeometry(db,id,out/"original",imported)!=imported) throw std::runtime_error("wrong retained version");
    std::cout << id << " " << context << "\n";
} catch(const std::exception& e){ std::cerr << e.what() << "\n"; return 1; }
