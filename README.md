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

Before allocating the Gelfond table, the application estimates peak RAM empirically from a representative sample of the actual Python dict/list/tuple/integer representation, with a 30% safety margin. If the Python runtime does not implement sys.getsizeof (as in PyPy), a conservative per-entry structural estimate is used instead. It compares this estimate with available host/cgroup RAM. If available memory is insufficient or cannot be determined, it asks for explicit confirmation (y/N, default No); declining skips the Gelfond allocation. The estimate and available RAM are included in the report. The Gelfond report includes s, the sorted table {k, b*a^(-k*s) (mod p)}, then t and the equation for x, table and second-sequence timings, progress, and ETA. The Pollard rho report includes the mapping, initial values, first/last five c and d states, their exponent representations, their logarithms when x is known, iteration count, timing, and ETA. The factor-base method preserves collected smooth relations and elimination state when the base expands, advances powers by one modular multiplication instead of recomputing each power, filters trial divisions with 32-prime block GCDs, and uses incremental sparse Gaussian elimination over F_q. Its report includes every attempted bound, the initial and revised bases with expansion reasons, first/last smooth relations (with vectors padded to the final base), the rank and base-prime logarithms, the target smooth power and vector, the final linear congruence, timing, and a rank-aware ETA. Run it under PyPy with `PYTHONPATH=src pypy3 -m C54 --a 3 --b 5 --p 592786665205807477199 --q 296393332602903738599 --method base --status-interval 10 --json base.json`; the implementation has no third-party runtime dependencies. For best WSL I/O performance, keep the repository inside the Linux filesystem (for example, under `~/projects`) rather than `/mnt/c`.

p and q are validated with Miller–Rabin. For inputs above 64 bits, this is a probable-prime test rather than a primality certificate. The supplied q must be the exact order of a modulo p. The factor-base method uses linear algebra over F_q and therefore requires prime q.

## Tests

    PYTHONPATH=src python -m unittest discover -s tests -v
