// Exhaustive four-input verification. Compile independently with a C++20 compiler.
// A wire denotes the cheaper-to-store member of {t,~t}; either phase can feed a gate.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>

using Wire = uint16_t;
using Wires = std::vector<Wire>;
constexpr int domain = 32768;
constexpr int min_cost = 30;
Wire key(unsigned truth) { return Wire(std::min(truth,65535u^truth)); }

std::array<Wire,5> gates(Wire x, Wire y) {
    // Four one-minterm gates (up to output complement), plus odd parity.
    return {Wire(x&y),Wire(x&(65535u^y)),Wire((65535u^x)&y),Wire(x|y),Wire(x^y)};
}

struct Hash {
    size_t operator()(const Wires& w) const {
        size_t h=w.size();
        for (Wire t:w) h=(h^t)*0x9e3779b185ebca87ull;
        return h;
    }
};

class Orbit {
    std::vector<std::vector<Wire>> actions;
    std::array<std::vector<int>,domain> align;
public:
    std::array<Wire,domain> orbit;
    Orbit() {
        orbit.fill(domain-1);
        std::array<int,4> perm{0,1,2,3};
        do {
            for(int phase=0;phase<16;++phase) {
                std::array<unsigned,15> one{};
                for(int r=0;r<15;++r) {
                    int dest=phase;
                    for(int b=0;b<4;++b) if(r&(1<<b)) dest^=1<<perm[b];
                    one[r]=1u<<dest;
                }
                std::vector<Wire> map(domain);
                // Signed complements form a quotient under xor, so normalized images compose by xor.
                for(unsigned t=1;t<domain;++t) {
                    map[t]=map[t&(t-1)]^key(one[std::countr_zero(t)]);
                    orbit[t]=std::min(orbit[t],map[t]);
                }
                actions.push_back(std::move(map));
            }
        } while(std::next_permutation(perm.begin(),perm.end()));
        orbit[0]=0;
        for(int t=1;t<domain;++t)
            for(int i=0;i<int(actions.size());++i)
                if(actions[i][t]==orbit[t]) align[t].push_back(i);
    }
    Wires canonical(const Wires& wires) const {
        // Use one invariant orbit as an anchor, considering every tied wire and stabilizer.
        Wire anchor=wires.front();
        for(Wire v:wires) {
            if(align[v].size()<align[anchor].size() ||
                (align[v].size()==align[anchor].size() && orbit[v]<orbit[anchor])) anchor=v;
        }
        Wires best, tmp(wires.size());
        for(Wire v:wires) if(orbit[v]==orbit[anchor])
            for(int g:align[v]) {
                const auto& map=actions[g];
                std::transform(wires.begin(),wires.end(),tmp.begin(),[&](Wire t){return map[t];});
                std::sort(tmp.begin(),tmp.end());
                if(best.empty() || tmp<best) best=tmp;
            }
        return best;
    }
};

int main(int argc,char**argv) {
    if(argc<3) return 2;
    const int cap=std::stoi(argv[1]);
    if(cap<0 || cap>1000) throw std::runtime_error("unsupported verification cap");
    Orbit group;
    Wires goals;
    for(int k=2;k<argc;++k) {
        unsigned raw=std::stoul(argv[k],nullptr,16);
        if(raw>65535) return 2;
        goals.push_back(group.orbit[key(raw)]);
    }
    std::array<int,domain> best, price, tag{};
    best.fill(std::numeric_limits<int>::max());
    std::array<bool,domain> wanted{};
    for(Wire v:goals) wanted[v]=true;
    for(int t=0;t<domain;++t) {
        const int k=std::popcount(unsigned(t));
        price[t]=2*k*(16-k);
        wanted[t]=std::find(goals.begin(),goals.end(),group.orbit[t])!=goals.end();
    }
    Wires pins;
    for(int b=0;b<4;++b) {
        unsigned truth=0;
        for(int r=0;r<16;++r) if(r&(1<<b)) truth|=1u<<r;
        pins.push_back(key(truth));
    }
    auto observe=[&](Wire t,int cost){
        if(wanted[t]) {
            auto& optimum=best[group.orbit[t]];
            optimum=std::min(optimum,cost);
        }
    };
    observe(0,0);
    for(Wire p:pins) observe(p,0);
    using Layer=std::unordered_set<Wires,Hash>;
    Layer current,next;
    current.emplace();
    int stamp=0,depth=0;
    while(!current.empty()) {
        uint64_t terminal=0;
        for(const Wires& state:current) {
            int cost=0;
            Wires wires=pins;
            wires.insert(wires.end(),state.begin(),state.end());
            for(Wire p:state) cost+=price[p];
            if(stamp==std::numeric_limits<int>::max()) {tag.fill(0);stamp=0;}
            ++stamp;
            tag[0]=stamp;
            for(Wire p:wires) tag[p]=stamp;
            for(size_t i=1;i<wires.size();++i) for(size_t j=0;j<i;++j) {
                for(Wire v:gates(wires[i],wires[j])) {
                    observe(v,cost);
                    const int child_cost=cost+price[v];
                    if(child_cost>cap || tag[v]==stamp) continue;
                    tag[v]=stamp;
                    if(cap-child_cost<min_cost) {
                        // No additional paid gate fits. A free last gate ignoring v was seen above.
                        ++terminal;
                        for(Wire p:wires) for(Wire f:gates(p,v)) observe(f,child_cost);
                    } else {
                        Wires child=state;
                        child.push_back(v);
                        next.insert(group.canonical(child));
                    }
                }
            }
        }
        std::cout<<"layer "<<depth++<<" states "<<current.size()<<" terminal "<<terminal<<std::endl;
        current.clear();
        current.swap(next);
    }
    for(int i=0;i<int(goals.size());++i) {
        const int v=best[goals[i]];
        std::cout<<"target "<<argv[2+i]<<" cap "<<cap<<" minimum ";
        if(v>cap) std::cout<<"absent"; else std::cout<<v;
        std::cout<<"\n";
    }
}
