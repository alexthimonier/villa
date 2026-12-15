// Verify a flag-only edit using VC3D's catalog, undo delta and save paths.
// Inputs: a scored fill.tifxyz, its volume UUID and a new output directory.
#include "vc/tracer/Tracer.hpp"
#include "SurfaceCatalog.hpp"
#include "segmentation/SegmentationUndoHistory.hpp"
#include "segmentation/SurfaceStoreEdit.hpp"
#include "vc_object_store/objects/GeometryExport.hpp"
#include "vc_object_store/objects/GeometryIngest.hpp"
#include <QCoreApplication>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace fs = std::filesystem;
using namespace vc::objects;
using Json = nlohmann::json;

static void check(bool ok, const std::string& message)
{
    if (!ok) throw std::runtime_error(message);
}

static cv::Mat flags(QuadSurface& surface)
{
    return surface.channel(INPAINT_SUPPORT_CHANNEL, SURF_CHANNEL_NORESIZE);
}

static void same(const cv::Mat& a, const cv::Mat& b, const std::string& what)
{
    check(!a.empty() && a.type() == b.type() && a.size() == b.size() &&
          cv::norm(a, b, cv::NORM_INF) == 0, "Mismatch in " + what);
}

int main(int argc, char** argv) try {
    QCoreApplication app(argc, argv);
    if (argc != 4) {
        std::cerr << "usage: vc3d-history FILL_TIFXYZ VOLUME_UUID NEW_DIRECTORY\n";
        return 2;
    }
    const fs::path input = argv[1], out = argv[3];
    const std::string volume = argv[2];
    check(fs::create_directories(out), "Choose a fresh output directory");
    const auto db = out / "check.vcobj";
    const auto key = INPAINT_SUPPORT_CHANNEL;
    const auto source = load_quad_from_tifxyz(input);
    const auto summary = source->meta.at(key);
    const auto originalFlags = flags(*source).clone();
    const auto originalPoints = source->rawPoints().clone();
    const auto generations = source->channel("generations", SURF_CHANNEL_NORESIZE).clone();
    check(originalFlags.type() == CV_8UC1 && originalFlags.size() == originalPoints.size(), "Invalid flags");
    const int count = cv::countNonZero(originalFlags);
    check(count > 0 && summary.at("filled_cells") == count, "Inconsistent source summary");
    std::vector<cv::Point> cells;
    cv::findNonZero(originalFlags, cells);
    const auto cell = cells.front();
    auto clearedFlags = originalFlags.clone();
    clearedFlags.at<uint8_t>(cell) = 0;
    std::cout << "Input " << originalFlags.rows << " x " << originalFlags.cols
              << ", edit row " << cell.y << " column " << cell.x
              << ", flag " << int(originalFlags.at<uint8_t>(cell)) << std::endl;

    auto batch = prepareGeometrySource("surface", input);
    check(batch.size() == 1, "Expected a single surface");
    const auto id = batch.front().object.uuid;
    OpenOptions options;
    options.author = "VC3D Inpaint regression";
    options.history = HistoryMode::On;
    {
        auto store = ObjectStore::create(db, options);
        auto write = store.write();
        ingestGeometryBatch(store, write, std::move(batch),
                            Json{{"volume_uuid", volume}, {"scale_factor", 1}}.dump());
        write.commit();
    }

    auto verifyExport = [&](const std::string& name, const cv::Mat& expected, bool hasSummary,
                            std::optional<ObjectVersion> pin = std::nullopt) {
        auto store = ObjectStore::open(db, options);
        const auto version = exportGeometry(store, id, out / name, pin);
        if (pin) check(version == *pin, "Incorrect version selected");
        const auto meta = Json::parse(std::ifstream(out / name / "meta.json"));
        check(meta.at("coordinates").at("volume_uuid") == volume, "Volume binding changed");
        const auto exported = load_quad_from_tifxyz(out / name);
        same(originalPoints, exported->rawPoints(), name + " XYZ");
        same(generations, exported->channel("generations", SURF_CHANNEL_NORESIZE), name + " generations");
        same(expected, flags(*exported), name + " support raster");
        std::cout << name << " v" << version.version << " flags=" << cv::countNonZero(flags(*exported))
                  << " summary=" << (!meta.contains(key) ? "absent" : meta.at(key) == summary ? "original" : "other")
                  << " maxXYZ=0 maxGeneration=0" << std::endl;
        check(hasSummary ? meta.at(key) == summary : !meta.contains(key), "Wrong exported summary: " + name);
        return version;
    };

    // Close each session, then reopen the saved head before the next operation.
    // Keep only the undo delta in memory between edit and undo.
    segmentation::UndoHistory undo;
    bool editableSummaryAtImport = false;
    enum class Action { Clear, Undo, Inspect };
    auto openInVC3D = [&](Action action, const ObjectVersion& expectedVersion) {
        auto session = std::make_shared<ObjectStoreSession>();
        const auto attachment = session->attach(db, options);
        auto opened = SurfaceCatalog::open(session, attachment, {volume, 1}, id);
        auto& surface = *opened.surface;
        check(opened.pin.reference() == expectedVersion, "VC3D opened an unexpected revision");
        same(originalPoints, surface.rawPoints(), "VC3D XYZ");
        same(action == Action::Undo ? clearedFlags : originalFlags, flags(surface), "reopened flags");
        check(surface.meta.at("source").at(key) == summary, "The original source summary changed");
        if (action == Action::Clear) {
            editableSummaryAtImport = surface.meta.contains(key) && surface.meta.at(key) == summary;
            std::vector<segmentation::VertexDelta> deltas{{cell.y, cell.x, originalPoints(cell)}};
            check(segmentation::clearInpaintSupport(surface, deltas), "Clear failed");
            check(!surface.meta.contains(key), "Stale summary after clear");
            check(undo.captureDelta(deltas), "Could not capture undo delta");
            same(clearedFlags, flags(surface), "in-memory clear");
        } else {
            check(surface.meta.at(key).is_null(), "Missing explicit invalidation in VC3D");
            if (action == Action::Inspect) return;
            const auto deltas = undo.takeLastDelta();
            check(deltas && segmentation::restoreInpaintSupport(surface, *deltas), "Undo failed");
            same(originalFlags, flags(surface), "in-memory undo");
        }
        SurfaceStoreEdit edit(session, opened.pin, opened.view);
        const auto snapshot = SurfaceStoreEdit::snapshotForSave(surface);
        edit.save(*snapshot, {cell.x, cell.y, 1, 1}, snapshot->channelNames());
        check(edit.pin().reference() != expectedVersion, "Save did not publish an edit");
    };

    const auto original = verifyExport("original", originalFlags, true);
    openInVC3D(Action::Clear, original);
    const auto edited = verifyExport("edited", clearedFlags, false);
    check(editableSummaryAtImport, "Imported summary unavailable for editing");
    verifyExport("original-after-edit", originalFlags, true, original);
    openInVC3D(Action::Undo, edited);
    const auto restored = verifyExport("undo", originalFlags, false);
    openInVC3D(Action::Inspect, restored);
    verifyExport("edited-after-undo", clearedFlags, false, edited);
    verifyExport("original-after-undo", originalFlags, true, original);
    check(original.version < edited.version && edited.version < restored.version, "Unexpected history");
    std::cout << "PASS" << std::endl;
} catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << std::endl;
    return 1;
}
