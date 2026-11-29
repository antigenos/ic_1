// Enumerate tied signal sets in the labeled pin orientation of each actual adder LUT.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <set>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>
using Wire=uint16_t;
using State=std::vector<Wire>;
struct Hash {
    size_t operator()(const State& s) const {
        size_t h=123;
        for(Wire w:s) h=(h^w)*1099511628211ULL;
        return h;
    }
};
std::array<Wire,5> gates(Wire a,Wire b) {
    return {Wire(a&b),Wire(a|b),Wire(a^b),Wire(a&~b),Wire(b&~a)};
}
int main(int argc,char**argv) {
    if(argc<4) return 2;
    std::string mode=argv[1];
    int cap=std::stoi(argv[2]);
    if(mode!="area" && mode!="activity") return 2;
    int smallest=mode=="area"?1:30;
    std::array<int,32768> goal,weight,seen{};
    goal.fill(-1);
    std::vector<int> alias(argc-3);
    for(int i=3;i<argc;++i) {
        int raw=std::stoi(argv[i],nullptr,16);
        if(raw<0 || raw>65535) return 2;
        int& index=goal[std::min(raw,raw^65535)];
        if(index<0) index=i-3;
        alias[i-3]=index;
    }
    for(unsigned v=0;v<32768;++v) {
        int k=std::popcount(v);
        weight[v]=mode=="area"?1:2*k*(16-k);
    }
    std::vector<int> best(argc-3,cap+1);
    std::vector<std::set<State>> ties(argc-3);
    auto observe=[&](Wire f,int cost,const State& paid,Wire last){
        int i=goal[f];
        if(i<0 || cost>best[i]) return;
        if(cost<best[i]) {ties[i].clear();best[i]=cost;}
        State key=paid;
        if(last) key.insert(std::lower_bound(key.begin(),key.end(),last),last);
        ties[i].insert(std::move(key));
    };
    std::unordered_set<State,Hash> layer,next;
    layer.emplace();
    int stamp=0;
    while(!layer.empty()) {
        for(const State& s:layer) {
            State avail{0x5555,0x3333,0x0f0f,0x00ff};
            avail.insert(avail.end(),s.begin(),s.end());
            int base=0;
            for(Wire v:s) base+=weight[v];
            ++stamp;
            seen[0]=stamp;
            for(Wire w:avail) seen[w]=stamp;
            for(size_t i=1;i<avail.size();++i) for(size_t j=0;j<i;++j) {
                for(Wire v:gates(avail[i],avail[j])) {
                    observe(v,base,s,0);
                    int cost=base+weight[v];
                    if(cost>cap || seen[v]==stamp) continue;
                    seen[v]=stamp;
                    if(cost+smallest>cap) {
                        for(Wire x:avail) for(Wire f:gates(x,v)) observe(f,cost,s,v);
                    } else {
                        State child=s;
                        child.insert(std::lower_bound(child.begin(),child.end(),v),v);
                        next.insert(std::move(child));
                    }
                }
            }
        }
        layer.clear();
        layer.swap(next);
    }
    for(int i=0;i<argc-3;++i) {
        int index=alias[i];
        if(ties[index].empty()) throw std::runtime_error("target absent");
        for(const State& s:ties[index]) {
            std::cout<<mode<<" "<<argv[i+3]<<" "<<best[index];
            for(Wire v:s) std::cout<<" "<<v;
            std::cout<<"\n";
        }
    }
}
