import unittest
from core.rules import RuleConfig
from solver.ga_engine import GeneticOptimizer

class TestGAEngine(unittest.TestCase):

    def test_optimization_loop(self):
        # Goal: 10x0, 10x90, 10x45, 10x-45 (Total 40)
        target = {0: 10, 90: 10, 45: 10, -45: 10}
        config = RuleConfig(max_contiguity=2) # Strict contiguity

        optimizer = GeneticOptimizer(target, config, pop_size=20, mutation_rate=0.2)
        optimizer.initialize_population()

        # Run for 5 generations (just to check no crash)
        best_solution = optimizer.evolve(generations=5)

        self.assertEqual(len(best_solution), 40)
        # Check fitness is reasonable
        fit = optimizer.calculate_fitness(best_solution)
        self.assertGreater(fit, 0.0)
        print(f"\nFinal Best Fitness: {fit}")

if __name__ == '__main__':
    unittest.main()
