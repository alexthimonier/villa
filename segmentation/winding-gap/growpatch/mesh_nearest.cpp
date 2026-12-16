// Point to closed triangle distance. No rejection radius or candidate-count cutoff.
// Internal nodes prune only by the squared distance to an enclosing box.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <vector>

namespace {
struct Vec {
    double x,y,z;
    Vec operator-(Vec b) const {return {x-b.x,y-b.y,z-b.z};}
    Vec operator+(Vec b) const {return {x+b.x,y+b.y,z+b.z};}
    Vec operator*(double s) const {return {x*s,y*s,z*s};}
    double axis(int k) const {return k==0 ? x : k==1 ? y : z;}
    Vec cross(Vec b) const {return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double dot(Vec b) const {return x*b.x+y*b.y+z*b.z;}
    double norm2() const {return dot(*this);}
};
Vec read(const double* v) {return {v[0],v[1],v[2]};}

struct Best {
    double d2=std::numeric_limits<double>::infinity();
    bool boundary=false;
    void update(double d, bool edge) {
        if(d<d2) {d2=d; boundary=edge;}
        else if(d==d2) boundary=boundary||edge;
    }
};
struct Triangle {
    Vec a, b, c;
    // Low 3 bits mark exterior edges ab,bc,ca. Upper 3 mark exterior vertices a,b,c.
    uint8_t marks;
    double key(int k) const {return a.axis(k)+b.axis(k)+c.axis(k);}
    void test(Vec p, Best& best) const {
        const Vec ab=b-a, ac=c-a, ap=p-a, n=ab.cross(ac);
        const double s=n.norm2();
        const double b1=ap.cross(ac).dot(n), c1=ab.cross(ap).dot(n), a1=s-b1-c1;
        if(s>0. && a1>=0. && b1>=0. && c1>=0.) {
            const double k=n.dot(ap);
            // Within rounding noise of an edge, report its topology, not a miss.
            const double tol=s*1.e-11;
            const bool ea=c1<=tol, eb=a1<=tol, ec=b1<=tol;
            const int mask=ea+2*eb+4*ec+8*(ec&&ea)+16*(ea&&eb)+32*(eb&&ec);
            best.update(k*k/s,(mask & marks)!=0);
            return;
        }
        auto segment=[&](Vec x, Vec y, int edge, int start, int end){
            const auto v=y-x, d=p-x;
            const double l2=v.norm2();
            const double t=l2? std::clamp(d.dot(v)/l2,0.,1.) : 0.;
            const int mask=edge | (t<=1e-11 ? start : 0) | (t>=1.-1e-11 ? end : 0);
            best.update((d-v*t).norm2(),(marks & mask)!=0);
        };
        segment(a,b,1,8,16);
        segment(b,c,2,16,32);
        segment(c,a,4,32,8);
    }
};
struct Node {
    std::array<double,3> lo{{INFINITY,INFINITY,INFINITY}}, hi{{-INFINITY,-INFINITY,-INFINITY}};
    int left=-1, right=-1, begin=0, end=0;
    void add(Vec p) {
        for(int k=0;k<3;++k) {
            lo[k]=std::min(lo[k],p.axis(k));
            hi[k]=std::max(hi[k],p.axis(k));
        }
    }
    double bound(Vec p) const {
        double d=0.;
        for(int k=0;k<3;++k) {
            double q=p.axis(k), h=std::max({lo[k]-q,0.,q-hi[k]});
            d+=h*h;
        }
        return d;
    }
};
struct Index {
    std::vector<Triangle> t;
    std::vector<Node> nodes;
    Index(int count,const double* xyz,const uint8_t* flags) {
        if(count<=0) throw std::invalid_argument("empty mesh");
        t.reserve(count);
        for(int i=0;i<count;++i,xyz+=9)
            t.push_back({read(xyz),read(xyz+3),read(xyz+6),flags[i]});
        nodes.reserve(static_cast<size_t>(count)/2+1);
        build(0,count);
    }
    int build(int begin,int end) {
        const int id=static_cast<int>(nodes.size());
        Node n;
        n.begin=begin;
        n.end=end;
        for(int i=begin;i<end;++i) {
            n.add(t[i].a); n.add(t[i].b); n.add(t[i].c);
        }
        nodes.push_back(n);
        if(end-begin>8) {
            int k=0;
            for(int j=1;j<3;++j) if(n.hi[j]-n.lo[j]>n.hi[k]-n.lo[k]) k=j;
            int mid=begin+(end-begin)/2;
            std::nth_element(t.begin()+begin,t.begin()+mid,t.begin()+end,
                [k](const Triangle& a,const Triangle& b){return a.key(k)<b.key(k);});
            const int left=build(begin,mid), right=build(mid,end);
            nodes[id].left=left;
            nodes[id].right=right;
        }
        return id;
    }
    void query(int id,Vec p,Best& best) const {
        const auto& n=nodes[id];
        if(n.left<0) {
            for(int i=n.begin;i<n.end;++i) t[i].test(p,best);
            return;
        }
        int a=n.left,b=n.right;
        double da=nodes[a].bound(p),db=nodes[b].bound(p);
        if(db<da) {std::swap(a,b); std::swap(da,db);}
        // Slack avoids pruning a coincident boundary in floating point.
        if(da<=best.d2*1.000000000001+1.e-18) query(a,p,best);
        if(db<=best.d2*1.000000000001+1.e-18) query(b,p,best);
    }
};
}
extern "C" void* nearest_new(int n,const double* xyz,const uint8_t* boundary) noexcept {
    try {return new Index(n,xyz,boundary);} catch (...) {return nullptr;}
}
extern "C" void nearest_delete(void* index) noexcept {
    delete static_cast<Index*>(index);
}
extern "C" void nearest_query(void* index,std::size_t n,const double* xyz,double* output,uint8_t* boundary) noexcept {
    for(std::size_t i=0;i<n;++i) {
        Best b;
        static_cast<const Index*>(index)->query(0,read(xyz+3*i),b);
        output[i]=std::sqrt(b.d2);
        boundary[i]=b.boundary;
    }
}
