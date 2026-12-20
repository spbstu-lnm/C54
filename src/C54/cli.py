"""Command-line interface for discrete logarithm laboratory work."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from .discrete_log import (
    AlgorithmInterrupted,
    DiscreteLogError,
    DiscreteLogProblem,
    DiscreteLogSolver,
    ResourceLimitError,
    RunResult,
    _available_memory_bytes,
    _format_bytes,
    _is_probable_prime,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="c54",
        description="Solve a^x = b (mod p), where a has order q, using Lab 4 methods.",
    )
    parser.add_argument("--a", type=int, required=True, help="base a")
    parser.add_argument("--b", type=int, required=True, help="target b")
    parser.add_argument("--p", type=int, required=True, help="prime modulus p")
    parser.add_argument("--q", type=int, required=True, help="order q of a modulo p")
    parser.add_argument(
        "--method", choices=("all", "rho", "gelfond", "base"), default="all",
        help="algorithm to run (default: all)",
    )
    parser.add_argument("--status-interval", type=float, default=10.0,
                        help="seconds between progress messages (default: 10)")
    parser.add_argument("--json", dest="json_path", type=Path,
                        help="write complete results, including partial results after Ctrl+C")
    parser.add_argument("--seed", type=int, default=0,
                        help="deterministic Pollard rho seed (default: 0)")
    parser.add_argument("--base-bound", type=int, default=100,
                        help="initial factor-base bound; the base is enlarged automatically")

    # These are opt-in safety valves. All are None by default, so algorithms
    # have no iteration, restart, time, table, or operation cap unless requested.
    parser.add_argument("--max-iterations", type=int, default=None,
                        help="optional total Pollard rho iteration limit (default: unlimited)")
    parser.add_argument("--max-restarts", type=int, default=None,
                        help="optional Pollard rho restart limit (default: unlimited)")
    parser.add_argument("--max-table-entries", type=int, default=None,
                        help="optional Gelfond table-size limit (default: unlimited)")
    parser.add_argument("--max-operations", type=int, default=None,
                        help="optional factor-base operation limit (default: unlimited)")
    parser.add_argument("--max-relations", type=int, default=None,
                        help="optional factor-base smooth-relation limit (default: unlimited)")
    parser.add_argument("--max-base-bound", type=int, default=None,
                        help="optional factor-base upper bound (default: unlimited)")
    parser.add_argument("--max-target-exponent", type=int, default=None,
                        help="optional target-power search limit (default: unlimited)")
    return parser




def _confirm_gelfond_memory(
    memory_estimate: dict[str, object],
    available_memory_bytes: int | None,
) -> bool:
    required = int(memory_estimate["estimated_peak_bytes"])
    print("\n[Gelfond] Memory preflight:", file=sys.stderr)
    print(f"  estimated peak RAM: {_format_bytes(required)}", file=sys.stderr)
    if available_memory_bytes is None:
        print("  available RAM: could not be determined", file=sys.stderr)
    else:
        print(f"  available RAM: {_format_bytes(available_memory_bytes)}", file=sys.stderr)

    if available_memory_bytes is not None and required <= available_memory_bytes:
        print("  assessment: available RAM appears sufficient; continuing.", file=sys.stderr)
        return True

    if available_memory_bytes is not None:
        print(
            f"  estimated shortage: {_format_bytes(required - available_memory_bytes)}",
            file=sys.stderr,
        )
    try:
        answer = input("Available RAM appears insufficient. Allocate the table anyway? [y/N]: ")
    except EOFError:
        print("No confirmation input available; Gelfond allocation cancelled.", file=sys.stderr)
        return False
    return answer.strip().lower() in {"y", "yes"}


def _write_result(report: dict[str, object], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def _print_result(result: RunResult) -> None:
    print(f"\n[{result.algorithm}] status: {result.status}")
    if result.x is not None:
        print(f"  discrete logarithm x = {result.x}")
    print(f"  iterations/operations: {result.iterations}")
    print(f"  elapsed: {result.elapsed_seconds:.3f} s")
    print("  report data:")
    print(json.dumps(result.details, ensure_ascii=False, indent=2, default=str))


def _make_progress_reporter() -> Callable[[dict[str, object]], None]:
    def report(status: dict[str, object]) -> None:
        print(
            "[progress] " + json.dumps(status, ensure_ascii=False, default=str),
            file=sys.stderr,
            flush=True,
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.status_interval < 0:
        parser.error("--status-interval must be non-negative")
    if args.base_bound < 2:
        parser.error("--base-bound must be at least 2")
    for name in (
        "max_iterations", "max_restarts", "max_table_entries", "max_operations",
        "max_relations", "max_base_bound", "max_target_exponent",
    ):
        value = getattr(args, name)
        if value is not None and value <= 0:
            parser.error(f"--{name.replace('_', '-')} must be positive")
    if args.max_base_bound is not None and args.max_base_bound < args.base_bound:
        parser.error("--max-base-bound must be greater than or equal to --base-bound")

    try:
        problem = DiscreteLogProblem(args.a, args.b, args.p, args.q)
    except DiscreteLogError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 2

    solver = DiscreteLogSolver(problem)
    progress = _make_progress_reporter()
    methods = {
        "rho": lambda: solver.solve_pollard_rho(
            max_iterations=args.max_iterations,
            max_restarts=args.max_restarts,
            seed=args.seed,
            status_interval=args.status_interval,
            progress=progress,
        ),
        "gelfond": lambda: solver.solve_gelfond(
            max_entries=args.max_table_entries,
            status_interval=args.status_interval,
            progress=progress,
        ),
        "base": lambda: solver.solve_factor_base(
            initial_bound=args.base_bound,
            max_bound=args.max_base_bound,
            max_relations=args.max_relations,
            max_operations=args.max_operations,
            max_target_exponent=args.max_target_exponent,
            status_interval=args.status_interval,
            progress=progress,
        ),
    }
    selected = list(methods) if args.method == "all" else [args.method]
    report: dict[str, object] = {
        "problem": {"a": problem.a, "b": problem.b, "p": problem.p, "q": problem.q},
        "equation": f"{problem.a}^x = {problem.b} (mod {problem.p}), 1 < x < {problem.q}",
        "validation": {
            "p_probable_prime": _is_probable_prime(problem.p),
            "q_probable_prime": _is_probable_prime(problem.q),
            "a_q_mod_p": pow(problem.a, problem.q, problem.p),
            "b_q_mod_p": pow(problem.b, problem.q, problem.p),
            "order_exact": problem.order_exact,
        },
        "results": [],
        "errors": [],
        "application_status": "completed",
    }
    interrupted = False
    failed = False
    try:
        # Preflight Gelfond before starting any potentially long-running method,
        # so --method all does not make the user wait for Pollard rho first.
        gelfond_memory_assessment: dict[str, object] | None = None
        gelfond_allocation_approved = True
        if "gelfond" in selected:
            gelfond_memory_assessment = solver.estimate_gelfond_memory()
            available_memory = _available_memory_bytes()
            gelfond_memory_assessment["available_memory_bytes"] = available_memory
            gelfond_memory_assessment["available_memory_human"] = _format_bytes(available_memory)
            gelfond_memory_assessment["memory_sufficient"] = (
                available_memory is not None
                and int(gelfond_memory_assessment["estimated_peak_bytes"]) <= available_memory
            )
            gelfond_allocation_approved = _confirm_gelfond_memory(
                gelfond_memory_assessment,
                available_memory,
            )

        for method in selected:
            try:
                memory_assessment = gelfond_memory_assessment if method == "gelfond" else None
                if method == "gelfond" and not gelfond_allocation_approved:
                    result = RunResult(
                        "Gelfond (baby-step giant-step)",
                        None,
                        0.0,
                        0,
                        "declined",
                        {
                            **(memory_assessment or {}),
                            "conclusion": "The user declined the table allocation after the memory preflight.",
                        },
                    )
                    report["results"].append(asdict(result))  # type: ignore[union-attr]
                    _print_result(result)
                    continue

                result = methods[method]()
                if memory_assessment is not None:
                    result.details.update(memory_assessment)
                    result.details["allocation_confirmed"] = (
                        not bool(memory_assessment["memory_sufficient"])
                    )
                report["results"].append(asdict(result))  # type: ignore[union-attr]
                _print_result(result)
                if result.status == "limit_reached":
                    failed = True
            except AlgorithmInterrupted as error:
                report["results"].append(asdict(error.result))  # type: ignore[union-attr]
                _print_result(error.result)
                report["application_status"] = "interrupted"
                interrupted = True
                break
            except ResourceLimitError as error:
                report["results"].append(asdict(error.result))  # type: ignore[union-attr]
                _print_result(error.result)
                failed = True
                break
            except (DiscreteLogError, ValueError, MemoryError) as error:
                error_report = {"method": method, "error": str(error)}
                report["errors"].append(error_report)  # type: ignore[union-attr]
                print(f"[{method}] ERROR: {error}", file=sys.stderr)
                failed = True
    except KeyboardInterrupt:
        # Covers an interrupt between algorithm methods or while assembling output.
        report["application_status"] = "interrupted"
        interrupted = True
        print("\nInterrupted by Ctrl+C.", file=sys.stderr)
    finally:
        if args.json_path is not None:
            try:
                _write_result(report, args.json_path)
                print(f"Full report saved to {args.json_path}")
            except OSError as error:
                print(f"Could not save JSON report: {error}", file=sys.stderr)
                failed = True

    if interrupted:
        return 130
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
