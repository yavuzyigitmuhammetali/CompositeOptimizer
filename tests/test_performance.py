import time
import numpy as np
from core.dna import LaminateDNA, check_contiguity_fast

def run_benchmark():
    print("--- BOEING OPTIMIZER PERFORMANCE BENCHMARK ---")
    print("Environment: M1/Apple Silicon (Numba Accelerated)")

    # 1. Data Generation
    N_PLIES = 10_000_000
    print(f"Generating {N_PLIES:,} plies...")
    stack = LaminateDNA.create_random(N_PLIES)

    # 2. Warm-up JIT
    print("Warming up JIT compiler...")
    check_contiguity_fast(stack[:100], 3)

    # 3. Benchmark
    print("Running Contiguity Check on 10 Million plies...")
    start_time = time.time()

    is_valid = check_contiguity_fast(stack, 3)

    end_time = time.time()
    duration_ms = (end_time - start_time) * 1000

    print(f"Result: {is_valid}")
    print(f"Time Taken: {duration_ms:.4f} ms")

    if duration_ms < 100:
        print("STATUS: SUPERSONIC 🚀 (Ready for Industrial Optimization)")
    elif duration_ms < 500:
        print("STATUS: FAST ⚡ (Acceptable)")
    else:
        print("STATUS: SLOW 🐢 (Check Numba installation)")

if __name__ == "__main__":
    run_benchmark()
