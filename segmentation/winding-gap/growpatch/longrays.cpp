// Intersect finite bidirectional rays with the two triangulations of a grid.
// A collision-free spatial hash indexes expanded quadrilateral bounds.
#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <unordered_map>
#include <vector>

struct Vec {
    double x, y, z;
    Vec operator-(Vec b) const { return {x - b.x, y - b.y, z - b.z}; }
    double dot(Vec b) const { return x * b.x + y * b.y + z * b.z; }
    Vec cross(Vec b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    double length() const { return std::sqrt(dot(*this)); }
};
struct Hit {
    double t, cosine, r, c, count;
};
struct Vertex {
    Vec p;
    int r, c;
};
using Quad = std::array<Vertex, 4>;
constexpr double radius = 56.;
constexpr int tile = 64;
long long key(int x, int y, int z) { return ((x + 1LL) * 4096 + y + 1) * 4096 + z + 1; }

void triangle(Vec origin, Vec dir, const Vertex &a, const Vertex &b, const Vertex &c, Hit &hit) {
    Vec e = b.p - a.p, f = c.p - a.p, h = dir.cross(f), s = origin - a.p;
    double det = e.dot(h);
    if (std::abs(det) < 1.e-10)
        return;
    double u = s.dot(h) / det;
    if (u < -1.e-8 || u > 1 + 1.e-8)
        return;
    Vec q = s.cross(e);
    double v = dir.dot(q) / det;
    if (v < -1.e-8 || u + v > 1 + 1.e-8)
        return;
    double t = f.dot(q) / det;
    if (std::abs(t) > radius)
        return;
    double r = a.r + u * (b.r - a.r) + v * (c.r - a.r),
           col = a.c + u * (b.c - a.c) + v * (c.c - a.c);
    double cosine = std::abs(det) / e.cross(f).length();
    if (hit.count == 0)
        hit = {t, cosine, r, col, 1};
    else if (std::abs(hit.t - t) > 1.e-5 || std::abs(hit.r - r) > 1.e-5 ||
             std::abs(hit.c - col) > 1.e-5)
        hit.count = 2; // at least two distinct intersections
    else
        hit.cosine = std::min(hit.cosine, cosine);
}

extern "C" int intersect(int rows, int cols, const Vec *ref, int n, const Vec *origins,
                         const Vec *dirs, Hit *hits) {
    std::unordered_map<long long, std::vector<int>> buckets;
    std::vector<Quad> quads;
    for (int r = 0; r < rows - 1; ++r)
        for (int c = 0; c < cols - 1; ++c) {
            const auto vertex = [&](int i, int j) { return Vertex{ref[i * cols + j], i, j}; };
            const Quad q = {vertex(r, c), vertex(r, c + 1), vertex(r + 1, c + 1), vertex(r + 1, c)};
            bool accept = true;
            double lo[3] = {1.e9, 1.e9, 1.e9}, hi[3] = {0, 0, 0};
            for (int i = 0; i < 4; ++i) {
                Vec p = q[i].p;
                if (!(p.x >= 0 && p.y >= 0 && p.z >= 0) || (p - q[(i + 1) % 4].p).length() > 40) {
                    accept = false;
                    break;
                }
                const double xyz[3] = {p.x, p.y, p.z};
                for (int j = 0; j < 3; ++j) {
                    if (xyz[j] > 64000)
                        return -1;
                    lo[j] = std::min(lo[j], xyz[j] - radius);
                    hi[j] = std::max(hi[j], xyz[j] + radius);
                }
            }
            if (!accept)
                continue;
            for (int x = std::floor(lo[0] / tile); x <= hi[0] / tile; ++x)
                for (int y = std::floor(lo[1] / tile); y <= hi[1] / tile; ++y)
                    for (int z = std::floor(lo[2] / tile); z <= hi[2] / tile; ++z)
                        buckets[key(x, y, z)].push_back(quads.size());
            quads.push_back(q);
        }
    for (int i = 0; i < n; ++i) {
        Vec p = origins[i], d = dirs[i];
        if (!(p.x >= 0 && p.y >= 0 && p.z >= 0) || !(std::abs(d.length() - 1.) < 1.e-8))
            continue;
        if (std::max({p.x, p.y, p.z}) > 64000)
            return -1;
        auto bucket = buckets.find(key(p.x / tile, p.y / tile, p.z / tile));
        if (bucket == buckets.end())
            continue;
        for (int id : bucket->second) {
            const auto &q = quads[id];
            triangle(p, d, q[0], q[1], q[2], hits[2 * i]);
            triangle(p, d, q[0], q[2], q[3], hits[2 * i]);
            triangle(p, d, q[0], q[1], q[3], hits[2 * i + 1]);
            triangle(p, d, q[1], q[2], q[3], hits[2 * i + 1]);
        }
    }
    return quads.size();
}
