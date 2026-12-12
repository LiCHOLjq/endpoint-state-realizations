# State-count certificates

These computations use the original research artifact in `../artifact`. The continuation probability is 17/20. Vertex numbers in the supplementary files are original network IDs.

## Reproduction

Use the Python environment described in the [artifact guide](../artifact/README.md). The checked run used Python 3.12.3, NumPy 2.5.5, SciPy 1.18.1 and python-flint 0.9.0, using the pinned Linux wheels. From the supplement directory run

```sh
python -B ../artifact/reproduce.py --check
python -B reproduce.py
python -B splits/verify.py
python -B air/verify.py
python -B count_transitions.py
python -B compare_fit.py
```

The second command rebuilds the endpoint tables, rechecks the saved witnesses and requires the result to match [results.json](results.json). If the artifact is elsewhere, pass `--artifact /path/to/artifact`. To repeat the reduced-graph witness search and save its certified results separately, run

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B reproduce.py --discover --output fresh_results.json
```

Discovery uses 18 deterministic shuffled orders to seek large feasible sets and disjoint forbidden groups. The rational verifier checks the sign of every block of a feasible candidate, and checks each claimed infeasibility with exact arithmetic. Any feasible candidates and packing can certify bounds. Search quality affects interval width.

## Computations

**Layer activity and zero-error state counts.** The four original edge archives are read using the independent layer-selection routine in `endpoint/external_verify.py`. Activity counts use positive degree *before* adding an isolated vertex's self-loop. Full-graph singleton classifications are read from `exact/rational.json` and converted to original vertex IDs with `data/inputs.json`. The one-pass and fixed-point subgraphs are each reconstructed and renormalized from their edges. Every singleton in each rebuilt problem is tested using `exact/rational.py`, including reconstruction of both rational layer resolvents. There are three ingredients in a lower bound: the number of visible vertices, the number individually excluded from having a single state, and the number of disjoint forbidden groups among the individually eligible vertices. A joint feasible set of size s gives the upper bound 2n − s.

| Rebuilt network | Vertices | Individually feasible | Verified joint set | Additional disjoint groups | Zero-error state bounds |
|---|---:|---:|---:|---:|---:|
| CS-Aarhus, one pass | 59 | 44 | 18 | 10 | 84–100 |
| CS-Aarhus, fixed point | 58 | 41 | 17 | 10 | 85–99 |
| EU Air, one pass | 43 | 12 | 12 | 0 | 74 |
| EU Air, fixed point | 31 | 27 | 14 | 6 | 41–48 |

**Global Bellman obstruction.** [payoffs.json](payoffs.json) contains two integer payoff vectors on scale 1,000. Omitted original IDs have zero payoff. For the target lower table P with denominator D = 2 × 10¹³, let sⱼ = D − ∑ₖ Pⱼₖ and v = Pq. Each scaled target expectation is in [vⱼ, vⱼ + 1000sⱼ]. For a fixed source i, the verified lower bound for every one-state-per-vertex chain is

```text
(20 vᵢ − 3 D qᵢ − 17 maxⱼ(vⱼ + 1000sⱼ)) / (37 × 1000 × D).
```

The computation uses Python integers after the archived integer walks. The resulting bounds exceed 0.00384253 at Lazega source 61 and 0.00349718 at Vickers–Chan source 25. Taken individually these payoffs exclude a visible-state chain. The split-set analysis below gives the final intervals.

**EU Air tolerance intervals.** The witness search in `endpoint/results_extended.json` supplies the full-graph source, pivot and destination IDs. The script independently recomputes the target on the integer grid and obtains a conservative rational lower bound for each positive witness. Numerator factors on the positive side use lower event masses. Negative-product factors use event upper bounds, and the denominator also uses upper bounds. The 43 scores in `tolerance_plateaux.ordered_witnesses` are sorted from largest to smallest, one for each distinct pivot in the saved records. Let d and b be the last and next-to-last verified lower bounds. The 226-state candidate's verified upper bound is u = 0.0008327152117. For 0 ≤ ε < d the optimal count is 227. For u ≤ ε < b it is 226. Both endpoints d and b arise from strict lower-bound comparisons, and the candidate upper bound u is inclusive. The interval d ≤ ε < u is unresolved by these certificates.

## Split-set witnesses

Write $C$ for the split labels, $G$ for a candidate endpoint table and $p=H_i f-(1-\alpha)f_i$ with $0\le f\le1$. After taking one step, paths either visit a singleton before or at stopping, or stop at a split label first. The continuation expectation is thus bounded by the larger of the largest singleton expectation and the largest split-label payoff. If the source-wise TV tolerance is $\varepsilon$, the test

$$
p-\alpha\max_j H_j f>(1+\alpha)\varepsilon
$$

implies that $C$ must meet the set of labels satisfying $\alpha f_c\ge p-\varepsilon$. To find a payoff missed by a trial split set, solve linear constraints with a positive common margin in this test and in $p-\varepsilon-\alpha f_c$ for each trial label. Quantization can change membership, so the saved vectors are checked independently after rounding.

The [split-set file](splits/witnesses.json) stores integer payoffs at scale 10,000 in the order of the supplied original IDs. The [verifier](splits/verify.py) rebuilds the row bounds from the original edge archives with integer arithmetic. It uses a lower bound on $p$ for the set test and an upper bound on every comparison expectation. This gives conservative supersets of the required sets. Any split set must meet all of them.

| Network | Payoffs | Excluded split choices | Smallest hitting set size | States at tolerance 0.001 | States at zero error |
|---|---:|---:|---:|---:|---:|
| Lazega | 30 | All 57,155 triples | 4 | 75–95 | 75–95 |
| Vickers–Chan | 4 | All 29 single labels | 2 | 31–38 | 32–38 |

Any smaller hitting set could be extended to the excluded size. A hitting set alone does not construct a realization. The zero-error lower bound takes the larger of the split-set bound and the one from disjoint forbidden sets. The verifier also checks the exact joint feasible sets and disjoint forbidden groups by integer elimination.

## Refined EU Air transition interval

The [second candidate](air/README.md) uses a transition denominator of $10^{10}$ and the same archived floating-point fit. Let $u'$ denote the exact rational maximum in its [certificate](air/certificate.json). With the same first-hit cutoff $d$, the unresolved interval becomes $[d,u')$, about 45.58% narrower than $[d,u)$. The exact threshold remains unknown. The state count is 226 from $u'$ through 0.0012 inclusive.

## Screening and transition counts

The [one-pass rule](../artifact/endpoint/phase_gate.txt) retains vertices active in both original layers. The [core rule](../artifact/endpoint/protocol.md) repeats removal and renormalization to a fixed point. The Aarhus and EU Air counts are respectively 12/59 and 26/43 after one pass, then 10/58 and 4/31 at the fixed point. Both restrictions clear the screen. The core protocol qualifies its request for eight witnesses by availability. There are 58 full-graph witnesses.

The [counting code](count_transitions.py) finds 1,957 positive entries in the full 368-state lift and 24,378 in the coarse 226-state chain. Its separate count of 227 active layer equations omits 141 known isolated-copy equations. Query answers must add back their point masses. This shortcut is distinct from the exact 227-state realization. None of the four lifts has an identical pair of same-label one-step laws, a necessary condition for a label-preserving strongly lumpable merger.

## Refit check

The [optional fresh fit](compare_fit.py) performs candidate search, quantization on denominator $10^7$ and full certification in a temporary directory. In the [recorded run](refit_check.json) 22 weights changed by one unit, 137 source numerators matched, and the largest absolute change of the other 47 was 48,000 on denominator $2\times10^{13}$. The maximum remained 0.0008327152117. Refitting may give different results on another platform.

## Verification record

[verification.json](verification.json) records package versions, SHA-256 digests, and checks performed on this public package. The original six-stage experiment was replayed in a fresh directory, its results passed the archived verifier, and all 184 source-specific EU Air certificate numerators matched the frozen model's record. Supplementary witness discovery was followed by a second run that verified the saved witnesses and compared the entire result with the published JSON. Source data attribution and licenses are in the [original data notice](../artifact/data/NOTICE.md).
