# C54

Object-oriented Python implementation of the three discrete-logarithm methods required by Cryptography Lab 4:

- Pollard rho for discrete logarithms;
- Gelfond's baby-step giant-step method;
- factor-base (index-calculus) method.

## Requirements

Python 3.10 or newer. Runtime code uses only the standard library.

## Run

All four problem parameters are supplied explicitly. The application does not read variant files:

    PYTHONPATH=src python -m C54 --a 3 --b 5 --p 592786665205807477199 --q 296393332602903738599 --method all --json report.json

Select one method with --method rho, --method gelfond, or --method base. The --status-interval option controls periodic progress messages (10 seconds by default). Press Ctrl+C to stop the active method; it prints and, when --json is specified, saves the partial report.

By default, the algorithms have no iteration, restart, time, table-size, or operation limit. Optional safety limits can be supplied explicitly: --max-iterations, --max-restarts, --max-table-entries, --max-operations, --max-relations, --max-base-bound, and --max-target-exponent. An explicitly configured limit is reported as limit_reached, not as proof that no logarithm exists.

The Gelfond report includes s, the sorted table {k, b*a^(-k*s) (mod p)}, then t and the equation for x, table and second-sequence timings, progress, and ETA. The Pollard rho report includes the mapping, initial values, first/last five c and d states, their exponent representations, their logarithms when x is known, iteration count, timing, and ETA. The factor-base report includes the initial and revised bases with their expansion reasons, smooth values and exponents, exponent vectors, the target smooth power and vector, modular Gaussian elimination, the final linear congruence, timing, and ETA.

p and q are validated with Miller–Rabin. For inputs above 64 bits, this is a probable-prime test rather than a primality certificate. The supplied q must be the exact order of a modulo p. The factor-base method uses linear algebra over F_q and therefore requires prime q.

## Tests

    PYTHONPATH=src python -m unittest discover -s tests -v
