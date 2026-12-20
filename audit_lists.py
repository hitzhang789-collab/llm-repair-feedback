"""Recompute expected outputs for the integer-list tasks using standalone oracles."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate, combinations, groupby, pairwise
import json
from pathlib import Path


def check_value(task, nums, k=None):
    n = len(nums)
    if task == "L01":
        # Counter preserves first-seen order at equal frequencies.
        return [x for x, _ in Counter(nums).most_common(k)]
    if task == "L02":
        prefix = accumulate(nums, initial=0)
        return sum(right - left == k for left, right in combinations(prefix, 2))
    if task in ("L03", "L06"):
        for width in range(n, 0, -1):
            for i in range(n - width + 1):
                span = nums[i:i + width]
                if task == "L03":
                    valid = len(set(span)) == width
                else:
                    diffs = [b - a for a, b in pairwise(span)]
                    valid = 0 not in diffs and all(a*b < 0 for a, b in pairwise(diffs))
                if valid:
                    return width
        return 0
    if task == "L04":
        if not 0 < k <= n:
            return None
        prefix = list(accumulate(nums, initial=0))
        return max(end - start for start, end in zip(prefix, prefix[k:]))
    if task == "L05":
        return [[x, len(list(run))] for x, run in groupby(nums)]
    if task == "L07":
        return [min(((j - i) % n for j, y in enumerate(nums) if y > x), default=0)
                for i, x in enumerate(nums)]
    if task == "L08":
        total = sum(nums)
        before = accumulate(nums, initial=0)
        return [i for i, (left, x) in enumerate(zip(before, nums)) if 2*left + x == total]
    if task == "L09":
        return sorted({j for i, j in combinations(range(n), 2)
                       if j - i <= k and nums[i] == nums[j]})
    if task == "L10":
        # In a consecutive range, value minus sorted index is constant.
        ranges = []
        for _, group in groupby(enumerate(sorted(set(nums))), lambda p: p[1] - p[0]):
            values = [x for _, x in group]
            ranges.append([values[0], values[-1]])
        return ranges
    if task == "L11":
        a = sorted(nums)
        return sum(bisect_right(a, k - x, hi=j) for j, x in enumerate(a))
    if task == "L12":
        return [x for i, x in enumerate(nums) if nums[:i].count(x) >= k.count(x)]
    raise ValueError(task)


def main():
    data = json.loads(Path(__file__).with_name('tasks.json').read_text(encoding='utf-8'))
    tasks = [t for t in data if t['id'].startswith('L')]
    if sorted(t['id'] for t in tasks) != [f'L{i:02d}' for i in range(1, 13)]:
        raise ValueError("Missing or duplicate list tasks")
    count = 0
    for t in tasks:
        for split, expected_len in [('visible', 3), ('hidden', 12)]:
            if len(t[split]) != expected_len:
                raise ValueError((t['id'], split, 'incorrect case count'))
            for i, row in enumerate(t[split], 1):
                actual = check_value(t['id'], *row['args'])
                if json.dumps(actual) != json.dumps(row['expected']):
                    raise AssertionError((t['id'], split, i, row['args'], actual, row['expected']))
                count += 1
    print(f"List audit passed: {len(tasks)} tasks, {count} cases.")


if __name__ == "__main__":
    main()
