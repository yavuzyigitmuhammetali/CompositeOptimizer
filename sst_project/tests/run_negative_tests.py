import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))

from sst_validator import SSTValidator  # noqa: E402


def run_case(name, grid, checks):
    print(f"\n=== {name} ===")
    v = SSTValidator(grid)
    for desc, fn in checks:
        result = fn(v)
        print(f"{desc}: {result}")


def main():
    # 1) Bad symmetry: flip one ply on one side.
    grid_sym_bad = [
        ["0", "45", "45", "0"],
        ["0", "45", "45", "0"],
    ]
    grid_sym_bad[0][1] = "0"  # break symmetry in panel 0

    # 2) Bad continuity: thinner panel has ply, thicker missing.
    grid_cont_bad = [
        ["-", "0", "0", "-"],
        ["0", "0", "-", "-"],
    ]

    # 3) Bad grouping physical: 0 0 DROP 0 0 with limit 3 => physical run of 4.
    grid_group_bad = [
        ["0", "0", "-", "0", "0"],
    ]

    # 4) Bad drop staggering: drops at k and k+1 in same transition.
    grid_drop_bad = [
        ["0", "0", "-", "-"],
        ["-", "-", "-", "-"],
    ]

    run_case(
        "Bad Symmetry",
        grid_sym_bad,
        [
            ("Symmetry", lambda v: v.check_symmetry()),
        ],
    )

    run_case(
        "Bad Continuity",
        grid_cont_bad,
        [
            ("Continuity", lambda v: v.check_continuity()),
        ],
    )

    run_case(
        "Bad Grouping (physical)",
        grid_group_bad,
        [
            ("Grouping limit=3", lambda v: v.check_grouping(limit=3)),
        ],
    )

    run_case(
        "Bad Drop Staggering",
        grid_drop_bad,
        [
            ("Drop staggering", lambda v: v.check_drop_staggering(symmetry=False)),
        ],
    )


if __name__ == "__main__":
    main()
