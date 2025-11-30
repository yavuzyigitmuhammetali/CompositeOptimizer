# Composite SST Optimizer

Boeing-grade Composite Laminate Stacking Sequence Table (SST) Optimizer.

## Features

- **17 Aerospace Design Rules**: CMH-17, MIL-HDBK-17F, FAA AC 20-107B compliant
- **Infinite Optimization**: Runs until you stop it, with adaptive strategies
- **Multi-Panel SST**: Automatic ply drop sequencing for tapered structures
- **High Performance**: Solution caching, parallel evaluation
- **Multiple Export Formats**: JSON, CSV, Text

## Quick Start

```python
from composite_sst_optimizer import CompositeOptimizer

# Create optimizer
optimizer = CompositeOptimizer()

# Setup panels (thick to thin)
optimizer.setup_panels([20, 18, 16, 14, 12])

# Run optimization
for progress in optimizer.optimize():
    print(f"Gen {progress.generation}: {progress.best_fitness:.2f}")
    
    if progress.generation >= 500:
        optimizer.stop()
        break

# Get results
sst = optimizer.get_best_sst()
optimizer.export("my_sst.json")
optimizer.print_summary()
```

## Installation

```bash
pip install -e .
```

## CLI Usage

```bash
# Optimize
python main.py optimize --panels 20,18,16,14,12 --generations 500

# Quick laminate
python main.py quick --plies 16 --type qi

# Validate
python main.py validate output.json
```

## Design Rules

| Rule | Type | Description |
|------|------|-------------|
| Symmetry | Hard | Mid-plane symmetry required |
| Balance | Hard | Equal +45° and -45° plies |
| Contiguity | Soft | Max 4 consecutive same-angle plies |
| Disorientation | Soft | Max 45° angle change between plies |
| 10% Rule | Soft | Min 10% each angle |
| Covering | Soft | Protect surface plies from drops |
| ... | ... | 11 more rules |

## Architecture

```
src/
├── api/           # High-level Facade API
├── cli/           # Command-line interface
├── core/
│   ├── models/    # Data models (Ply, Laminate, SST, etc.)
│   ├── rules/     # 17 design rules + engine
│   ├── genetic/   # GA with infinite optimization
│   └── sst/       # SST generation and validation
└── demo/          # Example scripts
```

## Testing

```bash
pytest tests/ -v
```

## License

MIT
