# Independent validation at α = 17/20

The server run finished at 2026-11-26 15:52:29 UTC. The output SHA-256 is `5fc7fa8232c74377beb3044ff238927672109fd2ed84f4ea5b2d25b8281b0aa9`. Each record includes the archive and raw-edge hashes, original vertex IDs and all passing source, pivot and target-set witnesses. Counts across scopes include repeated vertices.

| Network | Full | Common, one pass | Common, fixed point |
|---|---:|---:|---:|
| CS-Aarhus | 16/61 | 12/59 | 10/58 |
| Lazega Law Firm | 0/71 | 0/71 | 0/71 |
| Vickers 7th Graders | 0/29 | 0/29 | 0/29 |
| EU Air Transportation | 42/184 | 26/43 | 4/31 |

The numerator counts labels forced to split by a single pivot witness at maximum-row total variation tolerance 0.001. Independent integer comparisons classified all 736 scope–label combinations, with 110 above the threshold. A label below threshold may still require a split for other reasons.

The verifier reconstructs both layers from the original edge lists and integrates finite walks using downward-rounded integer arithmetic. The omitted geometric mass is $(17/20)^{205}<3.40\times10^{-15}$. A stored row's missing mass bounds the error for every destination set since each stored entry is a lower bound. The largest measured missing mass across the averaged row distributions was $4.345\times10^{-11}$. A separate sign-of-affine-gain optimization certified the reported scores to within $3\times10^{-9}$ and avoided reusing the production ratio ordering.

## Sharp state count on four visible labels

For the ordered source, pivot and target $S,V,T$, the four target probabilities $(H_{SV},H_{VT},H_{VV},H_{ST})$ equal $(51/800,17/40,3/20,0)$. Their path-product defect is $867/32000$. If four states represent four deterministic visible labels with nonempty fibres, each label has exactly one state. For a singleton pivot the first-visit decomposition gives $K_{SV}K_{VT}\le K_{VV}K_{ST}$. Under maximum-row TV error $e$, each of the four probabilities differs from its counterpart in $H$ by at most $e$. Substituting the lower endpoints for the left product and upper endpoints for the right product forces $e\ge 867/20440\approx0.04241683$ whenever the lower endpoints are nonnegative. Larger errors exceeding either left factor already satisfy the bound.

Five states suffice for zero error. Label the states $S,V_0,V_1,R,T$. From $S$ jump equiprobably to $V_0$ or $R$, from $V_0$ jump to $R$, and from $V_1$ jump to $T$. Both $R$ and $T$ absorb. The visible source $V$ starts at either copy with probability one half. The verifier calculates all 16 stopped endpoint probabilities as exact fractions and compares them with the frozen-layer target. Thus the minimum is five for $0\le e<867/20440$, including 0.001. The bound at the endpoint is inclusive for four-state errors and does not establish attainability there.

The two individual four-label layers and two further unequal rank-one layer pairs with five and seven labels produce no positive defect in exact arithmetic. For each rank-one pair, the one-step row distribution averaged across layers defines an exact homogeneous model. These are constructed null controls.

## Reproduction

The four source ZIPs are in `data/inputs/<network>/source.zip`. From the artifact root run the following with NumPy and SciPy installed.

```sh
python endpoint/external_verify.py data/inputs endpoint/results_extended.json zero_gates_replay.json
```

The server's one-core command used `taskset -c 0`, `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`. The result contains a fresh UTC timestamp for every run.
