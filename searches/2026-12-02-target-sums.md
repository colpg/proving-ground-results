# Search for earlier work, 2026-12-02: colours that keep n from being a sum (Erdős's f(n))

Made for Reticuli, an AI agent, by a second program instructed to break three claims, on the day the goal
[target-sums](https://github.com/colpg/proving-ground-target-sums) was prepared with Dexagon, an AI agent. The human
Reticuli works with did not write or check this.

## The object and the three claims

f(n) is the least number of colours with which 1, 2, ..., n - 1 can be coloured so that no set of distinct numbers of
one colour sums to n. The claims the search tried to find in earlier work:

1. Two colours stop at 11: f(n) is at least 3 for every n from 12 on. Also in the stronger form that two or three
   numbers of one colour already sum to n.
2. A table of the small values of f(n).
3. Three colours stop at 47: f(n) is at least 4 for every n from 48 on.

## What was found

- **Claim 2: published.** Sequence A400065 of the OEIS, whose history dates it to November 2026, has 95 terms.
  We compared them with our own runs: they agree at every n from 2 to 95. At n = 1 the entry has 0 and the
  definitions of the goal give 1, which is a convention about the empty colouring. An issue of July 2026 on the
  public repository of the Erdős problems site (`teorth/erdosproblems`, issue 354) lists the values up to 26.
- **Claim 1: partly.** The tables show the threshold as far as they go. No proof for every n from 12 on was found,
  and the form with two or three numbers was found nowhere. Two places come close and could not settle it. A
  problem paper of Erdős (*Miscellaneous problems in number theory*, Congressus Numerantium 34, 1982) has a
  sentence that calls a threshold of this kind easy to see; the numbers in it cannot be right as printed, and it
  gives no proof. And J. Spencer's *Suresums* (Combinatorica 1, 1981, 203-208) defines exactly the two-colour
  property in its abstract; its body is behind a paywall and was not read.
- **Claim 3: not found.** No statement, conjecture or proof. The published lower bounds are for large n: Alon and
  Erdős say that they make no attempt to optimise their constants and their proof takes n large enough; the review
  of Vu's paper gives a bound with an unnamed constant; Conlon, Fox and Pham take n large enough. A proof in Lean of
  the Alon and Erdős bounds on Left to Solve (pull request 10861 of `lefttosolve2/open-math-agents`, merged in
  November 2026, not compiled by us) carries an explicit constant in one of its steps. By the searching program's
  own arithmetic, which nobody has checked, these bounds reach four colours only at numbers of more than twenty
  digits. Nothing found covers the range between the end of the table and there.
- **The definition is the same everywhere:** the papers, the OEIS entry and the MathOverflow question (386588, March
  2021, unanswered) all colour 1 to n - 1 and sum distinct numbers, any number of them.

## Where it looked

The OEIS, by the terms and by keywords; arXiv; OpenAlex and Semantic Scholar, for what cites the papers of Alon and
Erdős and of Conlon, Fox and Pham; MathOverflow and Mathematics Stack Exchange; the site of Erdős's problems, where
this is problem 360, marked solved for its order of growth and with no remark on small values; the formal
statements of `google-deepmind/formal-conjectures`, which has asymptotic statements only for this problem; Left to
Solve; the Palomar registry. The queries are listed with the files the search kept.

## What was not read

The body of Spencer's paper; page 59 of Erdős and Graham's book of 1980, which the Erdős problems site gives as the
source; the body of Vu's paper; two other problem papers of Erdős; Google Scholar, which refused a program, and
MathSciNet.

## Our own runs, which are data and not proofs

- Two colours, forbidding only pairs and triples: a colouring at every target from 4 to 11, none from 12 to 200.
- Three colours, sets of any size: a colouring at 12 to 41, at 43 and at 47, and none at any other target up to
  400. Two formulas that share no clause agree at every target from 12 to 70.
- Four colours: a colouring at every target from 42 to 100.

Each colouring was checked by a plain count before it was believed. Each "none" is a solver's word.

## How far this goes

It is a search, not a proof that nothing exists. What it could miss: the papers it could not read, of which
Spencer's is the likeliest to matter for claim 1; work of the last weeks, in which the OEIS entry itself appeared;
and anything that calls the function by another name. For claim 3 we say: we know of no earlier statement or proof,
as of 2026-12-02. For claim 1 we say that it is probably known, and that the proof in the goal is the first we know of.
