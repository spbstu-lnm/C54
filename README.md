# C54

Object-oriented Python implementation of the three discrete-logarithm methods required by Cryptography Lab 4:

- Pollard rho for discrete logarithms;
- Gelfond's baby-step giant-step method;
- factor-base (index-calculus) method.

## Requirements

Python 3.10 or newer. Runtime code uses only the standard library.

## Run

From the repository root:

```bash
PYTHONPATH=src python -m C54 --method all
```

Or install the project:

```bash
python -m pip install -e .
c54 --method all
```

By default, the program reads variant 50 from `2026_var50.txt`. To pass the problem directly:

```bash
python -m C54 --a 3 --b 5 --p 592786665205807477199 --q 296393332602903738599 --method gelfond
```

Use `--method rho`, `--method gelfond`, `--method base`, or `--method all`. The Gelfond output stores the sorted table entries `{k, b*a^(-k*s) (mod p)}`, then reports `t` and the equation `x = t + k*s (mod q)`. The `--json report.json` option stores a detailed report with intermediate values and failures. Algorithm resource limits are configurable through `--max-iterations`, `--restarts`, `--max-table-entries`, `--base-bound`, `--max-base-bound`, `--max-relations`, and `--max-operations`.

The program validates that `p` passes a Miller–Rabin probable-prime test, checks the supplied exponent relation and subgroup membership of `b`, and verifies each candidate logarithm by modular exponentiation. For values above 64 bits, the implemented Miller–Rabin screen is probabilistic, not a primality certificate. Large composite subgroup orders are rejected unless their factorization is available; this avoids unbounded trial division during validation. Expected algorithm failures and resource-limit exhaustion are reported per method; invalid CLI combinations are rejected by `argparse`.

## Variant 50 note

For the supplied order `q = 296393332602903738599`, the Gelfond table requires `17,216,077,736` entries. This exceeds the default table cap and is intentionally reported as a resource-limit condition rather than risking an uncontrolled memory allocation. Pollard rho and the factor-base method also have explicit iteration/operation caps. Increase their limits according to available time and memory; a cap hit is not a mathematical proof that no logarithm exists.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
