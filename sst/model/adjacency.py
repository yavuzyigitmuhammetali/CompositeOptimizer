from __future__ import annotations

from sst.model.helpers import _bool_and, _bool_or


def build_adjacency(model, vars, data):
    active = vars["active"]
    R_full = data["R_full"]
    P = data["P"]
    row_map = data["row_map_full_to_model"]

    def active_at(r_full, p):
        return active[row_map[r_full]][p]

    next_is_k = [
        [[None for _ in range(P)] for _ in range(R_full)] for _ in range(R_full)
    ]
    has_below = [[None for _ in range(P)] for _ in range(R_full)]
    for p in range(P):
        for r in range(R_full):
            candidates = []
            for k in range(r + 1, R_full):
                adj = model.NewBoolVar(f"next_{r}_{k}_{p}")
                model.AddImplication(adj, active_at(r, p))
                model.AddImplication(adj, active_at(k, p))
                for t in range(r + 1, k):
                    model.AddImplication(adj, active_at(t, p).Not())
                next_is_k[r][k][p] = adj
                candidates.append(adj)
            if candidates:
                hb = _bool_or(
                    model,
                    [active_at(k, p) for k in range(r + 1, R_full)],
                    f"has_below_{r}_{p}",
                )
                has_below[r][p] = hb
                model.Add(sum(candidates) <= active_at(r, p))
                both = _bool_and(
                    model, [active_at(r, p), hb], f"has_next_{r}_{p}"
                )
                model.Add(sum(candidates) == both)
            else:
                hb = model.NewBoolVar(f"has_below_{r}_{p}")
                model.Add(hb == 0)
                has_below[r][p] = hb
    return {"next_is_k": next_is_k, "has_below": has_below}


__all__ = ["build_adjacency"]
