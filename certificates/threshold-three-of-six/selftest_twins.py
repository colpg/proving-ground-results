#!/usr/bin/env python3
"""selftest_twins.py: the case a review found on 2026-12-02, kept as a test.

Two circuits for the majority of 3 differ in one table entry that no input reaches. canonical() gives them one
description, so a list made with it holds one of the two. Spliced to "2 or 3 of 4 inputs are true" (new input fixed to
0), the first gives no circuit of 6 gates and the second gives some. So splicing only the list's circuit can miss
circuits; splicing the circuit WITH its twins must not. This fails if twins() does not produce the second from the
first, or if the old way would have found the same."""
import os, sys

os.environ["SPLICE_FAMILY"] = "sym"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import splice  # noqa: E402
splice.FAMILY = "sym"

A = [(6, 0, 1), (2, 2, 3), (14, 0, 3), (2, 4, 5)]; B = [(6, 0, 1), (2, 2, 3), (14, 0, 3), (6, 4, 5)]
maj3 = 0b1100; t = splice.target_mask(3, maj3)
assert splice.wires_of(3, A)[-1] == t and splice.wires_of(3, B)[-1] == t, "one of the two is not the majority of 3"
assert splice.canonical(3, A) == splice.canonical(3, B), "canonical() tells them apart: then this test is about nothing"
assert splice.canonical_exact(3, A) != splice.canonical_exact(3, B), "canonical_exact() does not tell twins apart"
tw = list(splice.twins(3, A)); assert tw[0] == A and B in tw, "twins() does not produce the second circuit from the first"
assert len({splice.canonical_exact(3, g) for g in tw}) == len(tw), "two twins have one exact description"
target = 0b01100                                   # 2 or 3 of 4 inputs are true; the new input fixed to 0 leaves the majority of 3
count = lambda ds: sum(1 for d in ds for _ in splice.extensions(4, d, target, 0))
old_way, second, new_way = count([A]), count([B]), count(tw)
for d in tw:
    for e in splice.extensions(4, d, target, 0):
        gates, o = splice.build(4, d, e, 0); assert len(gates) == 6 and splice.wires_of(4, gates)[o] == splice.target_mask(4, target)
assert old_way == 0 and second > 0 and new_way >= second, (old_way, second, new_way)
print("twins: %d of the first circuit, the second among them; splices that give the function: the first alone %d, the second alone %d, the first with its twins %d" % (len(tw), old_way, second, new_way))
