# Independent verification of the four-input lower bounds

The checker takes only a cap and raw target truth tables. It uses no precomputed optimum, witness, crossing profile, partner table, or code from the primary enumerator. The archived feasible circuits provide the opposite inequality. The verification model is DATE's uniform-input, unrestricted-fanout, phase-normalized two-input gate library with uncharged final gate. We checked the 11 explicitly named DATE timeouts plus the 0189 positive control. G++ 16.2.0, C++20 -O3 -DNDEBUG -march=x86-64-v2 -static; executable SHA-256 4a68e412e8bf59caea162667ce9adc61c5dd2d773d2897d0bbc78c8bfc06ac28.

A wire is its 16-bit truth table modulo complement, represented with the highest row zero. Each essential two-input Boolean gate is either a one-minterm function up to complement (four choices) or parity up to complement. With arbitrary input phases these choices are closed. A nonconstant intermediate with population k costs 2k(16-k), at least 30. In an optimum, duplicate or complemented signals can share a source, and dead, projection and constant gates can be removed without increasing cost. For a full-support target this preserves functional dependence on all four pins. A prefix thus needs only the set of paid signals. Alternative derivations of the same set have the same cost and possible successors.

Induction: start with the empty set and the four free pins. From each set enumerate every pair of distinct available wires and every gate type. Test the free output, and add every new nonconstant affordable signal. Signed pin permutations and wire complementation preserve costs and future gate choices. An orbit of signal sets therefore suffices; the anchor orbit is invariant and every action sending an eligible anchor to its orbit minimum is tried. When the remainder is below 30, only a free output can follow; one using the new wire is checked against every old wire, and all others already occur in the parent. There is no target pruning or removable-end bound. By induction each feasible optimum through the cap has been considered. Minima are recorded only at actual output gates (or free inputs/constants). This is a reproducible exhaustive proof with the checker as the trusted implementation. It is not a DRAT/LRAT artifact.

```
g++ -std=c++20 -O3 -DNDEBUG -march=x86-64-v2 -static independent.cpp -o verifier
./verifier 303 0189
./verifier 304 0189
./verifier 662 0189 179a 177e 16ad 16ac 169b 1698 1697 168e 168b 1689 1681
python replay.py
```

The two boundary runs returned absent and 304. lower-662.txt retains every layer and all 12 answers. replay.py constructs the partner relation anew from truth tables and permits exact reproduction of the causal contrasts using the two frozen prefix tables. It independently replays the available 177e circuit at 520. The native min-cost run and this counterfactual use different sources of evidence.
