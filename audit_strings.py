"""Independently check the S01-S12 labels without running any task code."""
import json
import re
import textwrap
from collections import Counter, deque
from itertools import groupby
from pathlib import Path
from string import ascii_letters


def split_pipes(s):
    out = [""]
    for i, c in enumerate(s):
        if c == "|" and (i - len(s[:i].rstrip("\\"))) % 2 == 0:
            out.append("")
        else:
            out[-1] += c
    return out


def turn(s):
    d = deque(s)
    rotations = []
    for _ in s:
        rotations.append("".join(d))
        d.rotate(-1)
    return rotations.index(min(rotations)) if s else 0


def flip(s):
    result = list(s)
    ix = [i for i, c in enumerate(s) if c in ascii_letters]
    for i, j in zip(ix, reversed(ix)):
        result[i] = s[j]
    return "".join(result)


def cancel(s):
    while re.search(r"(.)\1", s, re.S):
        s = re.sub(r"(.)\1", "", s, count=1, flags=re.S)
    return s


def balanced(s):
    while "()" in s:
        s = s.replace("()", "")
    return not s


def longest(s, valid):
    return max((j - i for i in range(len(s)) for j in range(i + 1, len(s) + 1)
                if valid(s[i:j])), default=0)


CHECK = {
    "S01": lambda s: max((k for k in range(1, len(s)) if s[:k] == s[-k:]), default=0),
    "S02": split_pipes,
    "S03": lambda s, k: sum(len(list(g)) >= k for _, g in groupby(s)),
    "S04": turn,
    "S05": lambda s: re.findall(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+", s),
    "S06": flip,
    "S07": lambda s, p: [i for i in range(len(s) - len(p) + 1)
                         if Counter(s[i:i+len(p)]) == Counter(p)],
    "S08": cancel,
    "S09": lambda s: longest(s, lambda t: "00" not in t and "11" not in t),
    "S10": lambda s, w: textwrap.wrap(" ".join(s.split()), width=w,
                                      break_long_words=False, break_on_hyphens=False),
    "S11": lambda a, b: len(a) == len(b) and len(set(a)) == len(set(b)) == len(set(zip(a, b))),
    "S12": lambda s: longest(s, balanced),
}


def main():
    tasks = json.loads(Path(__file__).with_name("tasks.json").read_text(encoding="utf-8"))
    found, n = set(), 0
    for task in tasks:
        key = task["id"]
        if key not in CHECK:
            continue
        if key in found:
            raise ValueError(f"Duplicate task {key}")
        found.add(key)
        seen = set()
        for split, size in (("visible", 3), ("hidden", 12)):
            if len(task[split]) != size:
                raise ValueError(f"{key} {split}: expected {size} cases")
            for row in task[split]:
                args = tuple(row["args"])
                if args in seen:
                    raise ValueError(f"{key}: duplicate input {args!r}")
                seen.add(args)
                actual, label = CHECK[key](*args), row["expected"]
                if json.dumps(actual) != json.dumps(label):
                    raise ValueError(f"{key} {split} {args!r}: computed {actual!r}, stored {label!r}")
                n += 1
    if set(CHECK) != found:
        raise ValueError(f"Missing tasks {set(CHECK) - found}")
    print(f"Verified {len(found)} string tasks and {n} cases.")


if __name__ == "__main__":
    main()
