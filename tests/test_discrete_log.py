import unittest

from C54.discrete_log import (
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
        result = self.solver.solve_gelfond(max_entries=100)
        self.assertEqual(result.x, 3)
        self.assertEqual(pow(2, result.x, 13), 8)
        self.assertEqual(result.details["database_first"][0], (0, 8))
        self.assertIn("x = t + k*s", result.details["equation"])

    def test_pollard_rho(self):
        result = self.solver.solve_pollard_rho(max_iterations=1000, restarts=4, seed=1)
        self.assertEqual(result.x, 3)
        self.assertEqual(pow(2, result.x, 13), 8)
        self.assertEqual(len(result.details["collision_c"]), 3)

    def test_factor_base(self):
        prime_order_problem = DiscreteLogProblem(2, 4, 7, 3)
        result = DiscreteLogSolver(prime_order_problem).solve_factor_base(
            initial_bound=5, max_bound=20, max_relations=100, max_operations=10000
        )
        self.assertEqual(result.x, 2)
        self.assertEqual(pow(2, result.x, 7), 4)
        self.assertIn("factor_base", result.details)
        self.assertIn("target_exponent_vector", result.details)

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

    def test_resource_limit(self):
        large = DiscreteLogProblem(3, 5, 592786665205807477199, 296393332602903738599)
        with self.assertRaises(ResourceLimitError) as context:
            DiscreteLogSolver(large).solve_gelfond(max_entries=1000)
        self.assertGreater(context.exception.details["required_entries"], 1000)


if __name__ == "__main__":
    unittest.main()
