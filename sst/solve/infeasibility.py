from __future__ import annotations


def assumption_context(model, enabled: bool):
    labels = {}

    def add_assumption(label: str):
        lit = model.NewBoolVar(f"assume_{len(labels)}")
        model.AddAssumption(lit)
        labels[lit.Index()] = label
        return lit

    return (add_assumption if enabled else None, labels)


def collect_infeasible_assumptions(solver, labels, enabled: bool):
    if not enabled or not labels:
        return []
    results = []
    for idx in solver.SufficientAssumptionsForInfeasibility():
        label = labels.get(idx, f"assumption_{idx}")
        results.append(label)
    return results


__all__ = ["assumption_context", "collect_infeasible_assumptions"]
