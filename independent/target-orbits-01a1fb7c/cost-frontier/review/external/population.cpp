// Controlled continuation ablation. Compile against the frozen refine.cpp.
#define REFINE_LIBRARY
#include "refine.cpp"

int minority(Wire p) {
    int k = std::popcount(p);
    return std::min(k, 16-k);
}

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    std::string mode = argv[1];
    if (mode != "exact" && mode != "population") return 2;
    // Chosen DAG computes z from x,y; each signal also has a direct primary-input recipe.
    Wire a = 0xaaaa, b = 0xcccc, c = 0xf0f0;
    Wire x = a ^ b, y = b ^ c, z = a ^ c;
    Recipes parity = {{0, 6}, {0, 5}, {0, 3}};
    if ((x ^ y) != z || (x ^ z) != y || (y ^ z) != x || removable(parity) != 7) return 7;
    Completion run(4, 520);
    int budget = run.next_budget();
    int open = run.open_count();
    int cap = run.set_limits(budget, true);
    if (budget != 670 || cap != 670 || open != 18 || run.two_ceiling != 544) return 3;
    auto& engine = run.engine;
    std::array<int, 9> pooled;
    pooled.fill(-1);
    for (Wire p : run.classes)
        if (p) pooled[minority(p)] = std::max(pooled[minority(p)], run.operand_ceiling[p]);
    int changed = 0;
    for (Wire p : run.classes) {
        if (!p) continue;
        if (run.operand_ceiling[p] != pooled[minority(p)]) ++changed;
        if (mode == "population") run.operand_ceiling[p] = pooled[minority(p)];
    }
    engine.cap = cap;
    engine.states = engine.edges = engine.rejected = engine.fringe = engine.terminal_cuts = 0;
    engine.direct(&run.operand_ceiling, run.two_ceiling);
    std::ofstream out(argv[2]);
    if (!out) return 4;
    out << "meta 4 " << budget << " " << engine.states << " " << engine.edges
        << " " << engine.fringe << " " << budget+1 << "\n";
    for (Wire f : run.classes) {
        const auto& w = engine.best[f];
        if (w.cost > cap) return 5;
        // A completed admissible search through cap proves the recorded minimum.
        out << "target " << f << " " << w.cost << " " << w.cost << " " << w.cost << " " << w.truth;
        for (Wire v : w.state) out << " " << v;
        out << "\n";
    }
    out.close();
    std::cout << "mode=" << mode << " open=" << open << " changed=" << changed
              << " g2=" << run.two_ceiling << " states=" << engine.states
              << " edges=" << engine.edges << " terminal=" << engine.terminal_cuts << "\n";
    return out ? 0 : 6;
}
