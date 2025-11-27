
import unittest
import numpy as np
from core.matrix_model import MasterSequence, PriorityVector
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer, DualChromosome

class TestSmartMutationSymmetry(unittest.TestCase):
    def test_smart_mutation_breaks_symmetry(self):
        """
        Test that _smart_mutate breaks symmetry when symmetry_enforced=True.
        This confirms the hypothesis that Smart Mutation is asymmetric.
        """
        print("\n=== Testing Smart Mutation Symmetry ===")
        
        # 1. Setup Symmetric Master Sequence (10 plies)
        # [0, 90, 45, -45, 0, 0, -45, 45, 90, 0]
        n_plies = 10
        half_stack = np.array([0, 90, 45, -45, 0], dtype=np.int8)
        full_stack = np.concatenate((half_stack, half_stack[::-1]))
        
        master = MasterSequence(full_stack)
        
        # 2. Configure Solver
        config = RuleConfig(
            symmetry_enforced=True,
            balance_enforced=True
        )
        
        # Panel counts (dummy)
        panel_counts = {0: 10} # One panel, full thickness
        
        # Optimizer
        optimizer = HybridAnytimeGeneticOptimizer(
            master_sequence=master,
            panel_ply_counts=panel_counts,
            config=config,
            symmetry_mode=True
        )
        
        # Mock Panel Targets to trigger Smart Mutation
        # We want to force a mutation. Let's say we need more 90s.
        optimizer.panel_target_counts = np.array([[0, 10, 0, 0]]) # Demand 10 90s (impossible, but forces mutation)
        
        # Create a symmetric individual
        # Priority vector doesn't matter much for this test, just needs to be valid
        priorities = np.ones((n_plies+1)//2, dtype=np.float64) # Half vector
        genome = DualChromosome(master.angles.copy(), priorities)
        
        # Verify initial symmetry
        self.assertTrue(self.is_symmetric(genome.master_angles), "Initial genome should be symmetric")
        print(f"Initial Genome: {genome.master_angles}")
        
        # 3. Force Smart Mutation
        # We need to bypass the probability checks in _smart_mutate or mock them.
        # Easier to call _identify_violations and _apply_smart_mutation directly if possible,
        # but they are internal.
        # Let's try calling _smart_mutate multiple times until it changes something.
        
        # Monkey patch random to force Smart Mutation path if needed, 
        # but let's just run it in a loop.
        
        mutated = False
        for i in range(50):
            # Create a copy to mutate
            test_genome = genome.copy()
            
            # Identify violations (should find some because we asked for 10 90s)
            violation_info = optimizer._identify_violations(test_genome)
            
            if violation_info:
                print(f"Violation Found: {violation_info}")
                # Manually apply smart mutation to ensure we test the logic
                optimizer._apply_smart_mutation(test_genome, violation_info)
                
                print(f"Mutated Genome: {test_genome.master_angles}")
                
                # Check Symmetry
                is_sym = self.is_symmetric(test_genome.master_angles)
                print(f"Is Symmetric? {is_sym}")
                
                if not is_sym:
                    print("SUCCESS: Symmetry broken by Smart Mutation!")
                    mutated = True
                    break
            else:
                print("No violations found (unexpected given targets)")
                
        if not mutated:
            self.fail("Smart Mutation did not trigger or did not modify the genome.")

    def is_symmetric(self, stack):
        return np.array_equal(stack, stack[::-1])

if __name__ == "__main__":
    unittest.main()
