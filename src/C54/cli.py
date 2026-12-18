"""Command-line interface for discrete logarithm laboratory work."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .discrete_log import (
    DiscreteLogError,
    DiscreteLogProblem,
    DiscreteLogSolver,
    _is_probable_prime,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="c54",
        description="Solve a discrete logarithm a^x = b (mod p) using Lab 4 methods.",
    )
    parser.add_argument("--a", type=int, help="base a")
    parser.add_argument("--b", type=int, help="target b")
    parser.add_argument("--p", type=int, help="modulus p")
    parser.add_argument("--q", type=int, help="order of a modulo p")
    parser.add_argument(
        "--variant-file",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "2026_var50.txt",
        help="file containing assignment variants (default: %(default)s)",
    )
    parser.add_argument("--variant", type=int, default=50, help="variant number in variant file")
    parser.add_argument(
        "--method", choices=("all", "rho", "gelfond", "base"), default="all",
        help="algorithm to run (default: all)",
    )
    parser.add_argument("--json", dest="json_path", type=Path, help="write full machine-readable report")
    parser.add_argument("--max-iterations", type=int, default=5_000_000, help="Pollard rho iteration limit")
    parser.add_argument("--restarts", type=int, default=12, help="Pollard rho restart count")
    parser.add_argument("--seed", type=int, default=0, help="deterministic Pollard rho random seed")
    parser.add_argument("--max-table-entries", type=int, default=2_000_000, help="Gelfond table memory limit")
    parser.add_argument("--base-bound", type=int, default=100, help="initial factor-base bound")
    parser.add_argument("--max-base-bound", type=int, default=10_000, help="maximum factor-base bound")
    parser.add_argument("--max-relations", type=int, default=20_000, help="maximum smooth relations")
    parser.add_argument("--max-operations", type=int, default=3_000_000, help="factor-base operation limit")
    return parser


def _load_variant(path: Path, variant: int) -> tuple[int, int, int, int]:
    if not path.is_file():
        raise ValueError(f"variant file not found: {path}")
    text = path.read_text(encoding="utf-8")
    section = False
    values: dict[str, int] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "Задание №4":
            section = True
            continue
        if section and stripped.startswith("Задание №"):
            break
        if section:
            for key in ("a", "b", "p", "q"):
                prefix = f"{key}="
                if stripped.startswith(prefix):
                    values[key] = int(stripped[len(prefix):].strip())
    if variant != 50:
        raise ValueError(f"variant {variant} is not present in the current data file")
    missing = {"a", "b", "p", "q"} - values.keys()
    if missing:
        raise ValueError(f"missing parameters in {path}: {', '.join(sorted(missing))}")
    return values["a"], values["b"], values["p"], values["q"]


def _write_result(result: dict[str, object], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    explicit = (args.a, args.b, args.p, args.q)
    if any(value is not None for value in explicit) and not all(value is not None for value in explicit):
        parser.error("--a, --b, --p and --q must be supplied together")
    if args.max_iterations <= 0 or args.restarts <= 0 or args.max_table_entries <= 0:
        parser.error("iteration, restart and table limits must be positive")
    if args.base_bound < 2 or args.max_base_bound < args.base_bound:
        parser.error("factor-base bounds must satisfy 2 <= --base-bound <= --max-base-bound")
    if args.max_relations <= 0 or args.max_operations <= 0:
        parser.error("factor-base limits must be positive")
    try:
        params = explicit if all(value is not None for value in explicit) else _load_variant(
            args.variant_file, args.variant
        )
        problem = DiscreteLogProblem(*params)
        solver = DiscreteLogSolver(problem)
        methods = {
            "rho": lambda: solver.solve_pollard_rho(args.max_iterations, args.restarts, args.seed),
            "gelfond": lambda: solver.solve_gelfond(args.max_table_entries),
            "base": lambda: solver.solve_factor_base(
                args.base_bound, args.max_base_bound, args.max_relations, args.max_operations
            ),
        }
        selected = list(methods) if args.method == "all" else [args.method]
        report: dict[str, object] = {
            "problem": {"a": problem.a, "b": problem.b, "p": problem.p, "q": problem.q},
            "equation": f"{problem.a}^x = {problem.b} (mod {problem.p}), 1 < x < {problem.q}",
            "validation": {
                "a_q_mod_p": pow(problem.a, problem.q, problem.p),
                "b_q_mod_p": pow(problem.b, problem.q, problem.p),
                "q_probable_prime": _is_probable_prime(problem.q),
                "order_exact": problem.order_exact,
                "note": "For a large composite q, exact order validation needs its prime factorization.",
            },
            "results": [],
            "errors": [],
        }
        for method in selected:
            try:
                result = methods[method]()
                report["results"].append(asdict(result))  # type: ignore[union-attr]
                print(f"[{method}] x = {result.x}")
                print(f"  iterations: {result.iterations}; time: {result.elapsed_seconds:.6f} s")
                print(f"  details: {json.dumps(result.details, ensure_ascii=False, default=str)}")
            except (DiscreteLogError, ValueError, MemoryError) as error:
                error_report: dict[str, object] = {"method": method, "error": str(error)}
                details = getattr(error, "details", None)
                if details:
                    error_report["details"] = details
                report["errors"].append(error_report)  # type: ignore[union-attr]
                print(f"[{method}] ERROR: {error}", file=sys.stderr)
        if args.json_path:
            _write_result(report, args.json_path)
            print(f"Full report saved to {args.json_path}")
        return 1 if report["errors"] else 0
    except (OSError, UnicodeError, ValueError, DiscreteLogError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
