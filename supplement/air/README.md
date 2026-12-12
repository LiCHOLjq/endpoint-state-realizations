# EU Air certificate on a finer transition grid

The [chain](candidate.npz) uses 226 states and the same 184 starting labels as the [coarser chain](../../artifact/endpoint/air226/README.md). Both come from the [same floating-point fit](../../artifact/endpoint/air226/result.npz). The two transition denominators are $10^{10}$ and $10^7$, respectively. Each chain has 24,378 positive transitions. The [fine-grid certificate](certificate.json) bounds the maximum source-wise total variation by

$$
\frac{497676691856426948681}{600000000000000000000000}
<0.0008294612 .
$$

Original source IDs 350 and 352 tie for the largest certified bound. The tie concerns upper bounds. The individual errors are unknown.

## Verification

Run from the repository root with NumPy and SciPy installed and Python assertions enabled.

```sh
python -B supplement/air/verify.py
```

The [verifier](verify.py) checks the hash of the archived fit and reconstructs its transition weights. It multiplies the nonnegative fitted probabilities by $10^{10}$ in binary64, floors the products, then distributes each row's remaining units in descending order of fractional remainder with ties broken by column order. It compares these integer weights with the stored chain and checks stochasticity, source labels and the 42 absorbing copies. The proof uses the resulting integer chain. It does not rely on the optimality of the original fit.

The first 184 entries of `labels` specify one designated start per original ID. The remaining 42 correspond to the split labels. The rows of `endpoint_witness` follow the hidden states and its columns follow `destination_ids`. The verifier uses the stored integer witness, rebuilds the two target layers from the raw archive and compares every field of the recomputed certificate, including all 184 source numerators. Matrix hashes use row-major signed little-endian 64-bit integers.

An optional command generates and checks a fresh auxiliary witness for this same transition matrix. Both output paths must be new.

```sh
python -B supplement/air/verify.py --new-model trial.npz --output trial.json
```

The floating solve can round a few witness entries differently across numerical backends. In this mode the program computes a new integer bound for every start. Use the first command to reproduce the published certificate exactly.

## Residual proof

Write $m=10^{10}$, $L=10^{13}$ and $D=2L$. The chain transition is $W/m$, where $W$ is the stored nonnegative integer matrix with every row summing to $m$. Let $E$ be the one-hot emission matrix. The true endpoint matrix $F$ satisfies

$$
(I-17W/(20m))F=(3/20)E.
$$

An integer table $X$ approximates $LF$. With the maximum absolute row-sum norm, the exact residual is

$$
\rho=\left\|20mX-3mLE-17WX\right\|_\infty=9476426948681.
$$

The inverse of $I-17W/(20m)$ is nonnegative with row sums $20/3$. It follows that $\|F-X/L\|_\infty\le\rho/(3mL)$. The verifier evaluates the residual with arbitrary-precision Python integers.

Let $P/D$ be the componentwise lower target table from 205 downward-rounded iterations per layer. Its missing mass in row $i$ equals $\sigma_i/D$, with $\sigma_i=D-\sum_jP_{ij}$. Match source $i$ to designated state $a_i$ by original ID. The triangle inequality gives

$$
B_i=\left\|2X_{a_i}-P_i\right\|_1+\sigma_i,
\qquad
\operatorname{TV}(F_{a_i},H_i)
\le \frac{B_i}{2D}+\frac{\rho}{6mL}.
$$

The largest $B_i$ equals 33,178,445,492. The JSON field `upper_numerators_by_source` gives each bound on the common denominator $6mL$ in `bound_denominator`. The JSON integers exceed the precision of binary64. Read them as exact integers.
