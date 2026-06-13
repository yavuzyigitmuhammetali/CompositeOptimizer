from __future__ import annotations

from sst.ui.leaderboard_state import (
    leaderboard_entry_fingerprint,
    leaderboard_fingerprint,
)


def test_leaderboard_entry_fingerprint_changes_when_payload_changes() -> None:
    base_entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": {
                "cards": [{"id": "DEFAULT", "E1": 135.0}],
            },
        },
    }
    updated_entry = {
        "signature": "sig1",
        "soft_penalty_total": 0,
        "solution_id": 1,
        "payload": {
            "panel_names": ["P1"],
            "grid": [["0"], ["90"]],
            "materials": {
                "cards": [{"id": "DEFAULT", "E1": 0.0}],
            },
        },
    }

    assert leaderboard_entry_fingerprint(base_entry) != leaderboard_entry_fingerprint(
        updated_entry
    )


def test_leaderboard_fingerprint_is_stable_for_reordered_dict_keys() -> None:
    left = {
        "solution_id": 1,
        "signature": "sig1",
        "payload": {"grid": [["0"]], "panel_names": ["P1"]},
        "soft_penalty_total": 0,
    }
    right = {
        "soft_penalty_total": 0,
        "payload": {"panel_names": ["P1"], "grid": [["0"]]},
        "signature": "sig1",
        "solution_id": 1,
    }

    assert leaderboard_entry_fingerprint(left) == leaderboard_entry_fingerprint(right)
    assert leaderboard_fingerprint([left]) == leaderboard_fingerprint([right])
