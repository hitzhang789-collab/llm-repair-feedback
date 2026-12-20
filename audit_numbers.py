"""Independent checks of all N01-N12 expected values, Python 3.12."""
import json
from itertools import permutations
from math import factorial
from pathlib import Path

# Construct valid numbers by permuting digits. 9876 covers the input limit 9000.
DISTINCT = sorted(int("".join(ds)) for length in range(1, 5)
                  for ds in permutations("0123456789", length)
                  if length == 1 or ds[0] != "0")


def check_value(task_id, args):
    match task_id, args:
        case "N01", [a, b]:
            # Compare exact distances after scaling by b. Prefer larger magnitude.
            return min(range(-abs(a), abs(a) + 1), key=lambda k: (abs(a - b*k), -abs(k)))
        case "N02", [n]:
            return sum(n % p == 0 and all(p % d for d in range(2, p))
                       for p in range(2, n + 1))
        case "N03", [now, start, step]:
            return min((t - now) % 1440 for t in range(start, 1440, step))
        case "N04", [n, d]:
            return "".join(map(str, range(n + 1))).count(str(d))
        case "N05", [w, h, s]:
            return sum(1 for _ in range(0, w, s) for _ in range(0, h, s))
        case "N06", [n]:
            return max(k for k in range(n + 1) if sum(range(k + 1)) <= n)
        case "N07", [n]:
            return n // max(d for d in range(1, n) if n % d == 0)
        case "N08", [n]:
            digits = str(factorial(n))
            return len(digits) - len(digits.rstrip("0"))
        case "N09", [n, a, b]:
            return len(set(range(a, n + 1, a)) ^ set(range(b, n + 1, b)))
        case "N10", [lo, hi, k]:
            return sum(i % k == 0 for i in range(lo, hi + 1))
        case "N11", [x, y, b]:
            for steps in range(2**b):
                if x == y:
                    return steps
                x = 0 if x == 2**b - 1 else x + 1
        case "N12", [n]:
            return next(v for v in DISTINCT if v >= n)
    raise ValueError((task_id, args))


def main():
    rows = json.loads(Path(__file__).with_name('tasks.json').read_text(encoding='utf-8'))
    seen, total, errors = set(), 0, []
    for row in rows:
        tid = row['id']
        if not tid.startswith("N"):
            continue
        if tid in seen:
            raise ValueError(f"Duplicate task {tid}")
        seen.add(tid)
        for split, count in (("visible", 3), ("hidden", 12)):
            if len(row[split]) != count:
                raise ValueError(f"Unexpected case count for {tid} {split}")
            for case in row[split]:
                total += 1
                value = check_value(tid, case["args"])
                if type(case["expected"]) is not int or value != case["expected"]:
                    errors.append((tid, split, case, value))
    if seen != {f"N{i:02}" for i in range(1, 13)}:
        raise ValueError(f"Unexpected task set: {seen}")
    print(f"{len(seen)} tasks, {total} cases, {len(errors)} mismatches")
    if errors:
        raise ValueError(errors)


if __name__ == "__main__":
    main()
