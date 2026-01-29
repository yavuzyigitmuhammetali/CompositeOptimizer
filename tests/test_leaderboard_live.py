import pytest

from sst.leaderboard import Leaderboard, signature_from_payload


def test_signature_stability():
    payload1 = {"grid": [["0", "90"], ["+45", "DROP"]], "artifacts": {"path": "/tmp/x"}}
    payload2 = {"grid": [["0", "90"], ["+45", "DROP"]], "artifacts": {"path": "/tmp/y"}}
    payload3 = {"grid": [["0", "90"], ["-45", "DROP"]]}

    sig1 = signature_from_payload(payload1)
    sig2 = signature_from_payload(payload2)
    sig3 = signature_from_payload(payload3)

    assert sig1 == sig2, "Signature must ignore non-core fields like artifacts."
    assert sig1 != sig3, "Different grids must have different signatures."


def test_leaderboard_sort_trim_tiebreak_and_dedupe():
    lb = Leaderboard(max_size=2)

    e1 = {
        "solution_id": 1,
        "timestamp_ms": 1000,
        "soft_penalty_total": 10,
        "signature": "a",
    }
    e2 = {
        "solution_id": 2,
        "timestamp_ms": 900,
        "soft_penalty_total": 5,
        "signature": "b",
    }
    e3 = {
        "solution_id": 3,
        "timestamp_ms": 800,
        "soft_penalty_total": 5,
        "signature": "c",
    }

    snap1 = lb.add_solution(dict(e1))
    assert snap1.changed is True
    assert [e["signature"] for e in snap1.entries] == ["a"]

    snap2 = lb.add_solution(dict(e2))
    assert snap2.changed is True
    assert [e["signature"] for e in snap2.entries] == ["b", "a"]

    # Tie-break: same penalty => earlier timestamp_ms wins.
    snap3 = lb.add_solution(dict(e3))
    assert snap3.changed is True
    assert [e["signature"] for e in snap3.entries] == ["c", "b"]

    # Duplicate signature must not insert a row.
    snap_dup = lb.add_solution(dict(e3))
    assert snap_dup.changed is False
    assert snap_dup.is_duplicate is True
    assert [e["signature"] for e in snap_dup.entries] == ["c", "b"]

