from __future__ import annotations

import random


def pytest_runtest_setup(item):
    random.seed(0)
    try:
        import numpy as np
    except ImportError:
        return
    np.random.seed(0)
