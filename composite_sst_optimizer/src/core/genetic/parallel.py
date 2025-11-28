"""
Parallel processing utilities for the genetic algorithm.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Iterable, List, Optional, TypeVar

T = TypeVar("T")
R = TypeVar("R")


def parallel_map(function: Callable[[T], R], items: Iterable[T], max_workers: Optional[int] = None) -> List[R]:
    """
    Apply function to items in parallel.
    
    Args:
        function: Function to apply
        items: Iterable of inputs
        max_workers: Optional worker count
        
    Returns:
        List of results in submission order
    """
    results: List[R] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {executor.submit(function, item): idx for idx, item in enumerate(items)}
        ordered: List[Optional[R]] = [None] * len(future_map)
        for future in as_completed(future_map):
            idx = future_map[future]
            ordered[idx] = future.result()
    # type: ignore[arg-type]
    return [r for r in ordered if r is not None]
