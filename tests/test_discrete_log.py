import unittest
from unittest.mock import patch

from C54.cli import _build_parser, _confirm_gelfond_memory
from C54.discrete_log import (
    AlgorithmInterrupted,
    DiscreteLogProblem,
    DiscreteLogSolver,
    InvalidInputError,
    NoSolutionError,
    ResourceLimitError,
)


class DiscreteLogTests(unittest.TestCase):
    def setUp(self):
        self.problem = DiscreteLogProblem(2, 8, 13, 12)
        self.solver = DiscreteLogSolver(self.problem)

    def test_gelfond(self):
        result = self.solver.solve_gelfond()
        self.assertEqual(result.x, 3)
        self.assertEqual(pow(2, result.x, 13), 8)
        self.assertEqual(result.details["database_first"][0], (0, 8))
        self.assertIn("x = t + k*s", result.details["equation"])
        self.assertGreater(result.details["estimated_peak_bytes"], 0)
        self.assertGreaterEqual(result.details["safety_factor"], 1.0)

    def test_gelfond_keyboard_interrupt_preserves_table(self):
        def interrupt(_status):
            raise KeyboardInterrupt

        with self.assertRaises(AlgorithmInterrupted) as context:
            self.solver.solve_gelfond(status_interval=0, progress=interrupt)
        result = context.exception.result
        self.assertEqual(result.status, "interrupted")
        self.assertIn("database_first", result.details)
        self.assertIn("estimated_remaining_seconds", result.details)

    def test_pollard_rho(self):
        result = self.solver.solve_pollard_rho(seed=1)
        self.assertEqual(result.x, 3)
        self.assertEqual(pow(2, result.x, 13), 8)
        self.assertIn("trace_first", result.details)
        self.assertTrue(result.details["trace_first"][0]["log_a_c"] is not None)

    def test_pollard_keyboard_interrupt_preserves_trace(self):
        calls = 0

        def interrupt(_status):
            nonlocal calls
            calls += 1
            if calls >= 2:
                raise KeyboardInterrupt

        with self.assertRaises(AlgorithmInterrupted) as context:
            self.solver.solve_pollard_rho(seed=1, status_interval=0, progress=interrupt)
        result = context.exception.result
        self.assertEqual(result.status, "interrupted")
        self.assertIn("trace_first", result.details)
        self.assertIn("estimated_remaining_seconds", result.details)
        self.assertIsInstance(result.details["trace_first"][0]["log_a_c"], str)
        self.assertIsInstance(result.details["trace_first"][0]["log_a_d"], str)

    def test_factor_base(self):
        prime_order_problem = DiscreteLogProblem(2, 4, 7, 3)
        result = DiscreteLogSolver(prime_order_problem).solve_factor_base(
            initial_bound=5, status_interval=0
        )
        self.assertEqual(result.x, 2)
        self.assertEqual(pow(2, result.x, 7), 4)
        self.assertIn("factor_base", result.details)
        self.assertIn("target_exponent_vector", result.details)
        self.assertIn("linear_algebra", result.details)
        self.assertIn("linear_congruence_method", result.details)
        self.assertIn("factor_base_history", result.details)
        self.assertGreaterEqual(len(result.details["factor_base_history"]), 1)

    def test_factor_base_keyboard_interrupt_preserves_data(self):
        prime_order_problem = DiscreteLogProblem(2, 4, 7, 3)
        solver = DiscreteLogSolver(prime_order_problem)

        def interrupt(_status):
            raise KeyboardInterrupt

        with self.assertRaises(AlgorithmInterrupted) as context:
            solver.solve_factor_base(initial_bound=5, status_interval=0, progress=interrupt)
        result = context.exception.result
        self.assertEqual(result.status, "interrupted")
        self.assertIn("factor_base_size", result.details)
        self.assertIn("estimated_remaining_seconds", result.details)
        self.assertIn("factor_base_history", result.details)

    def test_invalid_order(self):
        with self.assertRaises(InvalidInputError):
            DiscreteLogProblem(2, 8, 13, 6)

    def test_target_outside_subgroup(self):
        with self.assertRaises(NoSolutionError):
            DiscreteLogProblem(3, 2, 13, 3)

    def test_reject_non_prime_modulus(self):
        with self.assertRaises(InvalidInputError):
            DiscreteLogProblem(2, 8, 15, 4)

    def test_log_outside_required_interval(self):
        with self.assertRaises(NoSolutionError):
            DiscreteLogProblem(2, 2, 13, 12)


    def test_gelfond_memory_estimate_is_positive_and_scales(self):
        small = self.solver.estimate_gelfond_memory()
        large_problem = DiscreteLogProblem(3, 5, 592786665205807477199, 296393332602903738599)
        large = DiscreteLogSolver(large_problem).estimate_gelfond_memory()
        self.assertGreater(small["estimated_peak_bytes"], 0)
        self.assertGreater(large["estimated_peak_bytes"], small["estimated_peak_bytes"])
        self.assertGreaterEqual(large["safety_factor"], 1.0)

    def test_gelfond_memory_estimate_falls_back_when_getsizeof_is_unsupported(self):
        with patch("C54.discrete_log.sys.getsizeof", side_effect=TypeError("not supported")):
            estimate = self.solver.estimate_gelfond_memory()

        self.assertEqual(
            estimate["measurement_method"],
            "portable conservative fallback (sys.getsizeof unavailable)",
        )
        self.assertIsNone(estimate["measured_sample_bytes"])
        self.assertGreater(estimate["estimated_bytes_per_entry"], 384)
        self.assertGreater(estimate["estimated_peak_bytes"], 0)

    def test_gelfond_memory_confirmation_defaults_to_no(self):
        estimate = {"estimated_peak_bytes": 2 * 1024**3}
        with patch("builtins.input", return_value="n"):
            self.assertFalse(_confirm_gelfond_memory(estimate, 1024**3))

    def test_gelfond_memory_confirmation_accepts_yes(self):
        estimate = {"estimated_peak_bytes": 2 * 1024**3}
        with patch("builtins.input", return_value="y"):
            self.assertTrue(_confirm_gelfond_memory(estimate, 1024**3))

    def test_gelfond_skips_confirmation_when_ram_is_sufficient(self):
        estimate = {"estimated_peak_bytes": 1024}
        with patch("builtins.input", side_effect=AssertionError("unexpected prompt")):
            self.assertTrue(_confirm_gelfond_memory(estimate, 4096))

    def test_gelfond_unknown_available_memory_requires_confirmation(self):
        estimate = {"estimated_peak_bytes": 2 * 1024**3}
        with patch("builtins.input", return_value="n"):
            self.assertFalse(_confirm_gelfond_memory(estimate, None))

    def test_ctrl_c_during_memory_prompt_propagates(self):
        estimate = {"estimated_peak_bytes": 2 * 1024**3}
        with patch("builtins.input", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                _confirm_gelfond_memory(estimate, 1024**3)

    def test_optional_limits_are_unset_by_default(self):
        args = _build_parser().parse_args(["--a", "2", "--b", "8", "--p", "13", "--q", "12"])
        self.assertIsNone(args.max_iterations)
        self.assertIsNone(args.max_restarts)
        self.assertIsNone(args.max_table_entries)
        self.assertIsNone(args.max_operations)
        self.assertIsNone(args.max_relations)
        self.assertIsNone(args.max_base_bound)
        self.assertIsNone(args.max_target_exponent)
        self.assertFalse(hasattr(args, "variant_file"))

    def test_gelfond_optional_limit(self):
        large = DiscreteLogProblem(3, 5, 592786665205807477199, 296393332602903738599)
        with self.assertRaises(ResourceLimitError) as context:
            DiscreteLogSolver(large).solve_gelfond(max_entries=1000)
        self.assertGreater(context.exception.result.details["required_entries"], 1000)


if __name__ == "__main__":
    unittest.main()
