from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from ortools.sat.python import cp_model


def _bool_eq(model: cp_model.CpModel, left, right, name: str) -> cp_model.IntVar:
    eq = model.NewBoolVar(name)
    model.Add(left == right).OnlyEnforceIf(eq)
    model.Add(left != right).OnlyEnforceIf(eq.Not())
    return eq


def _bool_neq(model: cp_model.CpModel, left, right, name: str) -> cp_model.IntVar:
    ne = model.NewBoolVar(name)
    model.Add(left != right).OnlyEnforceIf(ne)
    model.Add(left == right).OnlyEnforceIf(ne.Not())
    return ne


def _bool_and(model: cp_model.CpModel, lits: Sequence, name: str) -> cp_model.IntVar:
    b = model.NewBoolVar(name)
    model.AddBoolAnd(lits).OnlyEnforceIf(b)
    model.AddBoolOr([lit.Not() for lit in lits] + [b])
    return b


def _bool_or(model: cp_model.CpModel, lits: Sequence, name: str) -> cp_model.IntVar:
    b = model.NewBoolVar(name)
    model.AddBoolOr(list(lits) + [b.Not()])
    for lit in lits:
        model.AddImplication(lit, b)
    return b


def _enforce_if(constraint: cp_model.Constraint, assumption) -> cp_model.Constraint:
    if assumption is not None:
        constraint.OnlyEnforceIf(assumption)
    return constraint


def _intvar_ub(var: cp_model.IntVar) -> int:
    domain_attr = getattr(var, "domain", None)
    if domain_attr is not None:
        # OR-Tools 9.15+ exposes a Domain object with max()/min().
        try:
            return int(domain_attr.max())
        except Exception:
            # Best-effort fallback for sequence-like domain objects.
            try:
                return int(domain_attr[-1])
            except Exception:
                pass
    domain = var.Proto().domain
    return int(domain[-1])


def scale_lexicographic_tiers(
    tiers: List[List[Tuple[cp_model.IntVar, int]]],
) -> List[List[Tuple[cp_model.IntVar, int]]]:
    scaled: List[List[Tuple[cp_model.IntVar, int]]] = [None] * len(tiers)
    lower_total = 0
    for idx in reversed(range(len(tiers))):
        factor = lower_total + 1
        scaled[idx] = [(var, weight * factor) for var, weight in tiers[idx]]
        max_sum = sum(weight * _intvar_ub(var) for var, weight in tiers[idx])
        lower_total += max_sum * factor
    return scaled


__all__ = [
    "_bool_eq",
    "_bool_neq",
    "_bool_and",
    "_bool_or",
    "_enforce_if",
    "_intvar_ub",
    "scale_lexicographic_tiers",
]
