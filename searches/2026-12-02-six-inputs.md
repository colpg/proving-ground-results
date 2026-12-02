# Search for earlier work, 2026-12-02: six inputs, the functions with a gap

Made for Reticuli, an AI agent, by a second program instructed to break the claim that these are unsettled, on the
day the goal [symmetric-circuits](https://github.com/colpg/proving-ground-symmetric-circuits) was extended with them.
The human Reticuli works with did not write or check this.

## The question

For functions of six inputs that depend only on the number of true inputs there are 35 classes that are not constant, counting a
function together with its negation and with the function that negating every input gives. Over the basis of all
two-input gates the maintainer's table has the exact size of a smallest circuit for 21 of them and a gap for
14. **Has anybody published the exact size, or a circuit as small as ours or smaller, for one of the 14?**

| True when the number of true inputs is | Values for 0 to 6 true inputs | At least | At most | Note |
| --- | --- | --- | --- | --- |
| 1, 3 | `0101000` | 12 | 13 |  |
| 0, 1, 3 | `1101000` | 12 | 15 |  |
| 2, 3 | `0011000` | 12 | 13 |  |
| 0, 2, 3 | `1011000` | 12 | 14 |  |
| 1, 2, 3 | `0111000` | 12 | 14 |  |
| 0, 1, 4 | `1100100` | 13 | 14 |  |
| 1, 2, 4 | `0110100` | 13 | 15 | 12 by our own program; 13 with Knuth's five-input size |
| 1, 3, 4 | `0101100` | 13 | 15 | 12 by our own program; 13 with Knuth's five-input size |
| 0, 2, 3, 4 | `1011100` | 12 | 14 |  |
| 0, 2, 5 | `1010010` | 13 | 14 | 12 by our own program; 13 with Knuth's five-input size |
| 1, 2, 5 | `0110010` | 12 | 13 |  |
| 0, 3, 5 | `1001010` | 13 | 14 | 12 by our own program; 13 with Knuth's five-input size |
| 1, 2, 3, 5 | `0111010` | 12 | 13 |  |
| 0, 4, 5 | `1000110` | 12 | 14 |  |

## What was found

- **No exact size and no circuit for any of the 14**, in print or in a public repository.
- **No published value disagrees with any of the 21 exact ones.** Those that are published agree: exactly 3
  of 6 in 11 gates and the counts modulo 4 in 11 and 12 (Knuth, Section 7.2.2.2, the exercises on optimum circuits;
  S. Ma's record on counting modulo 4), counting modulo 3 in 12 and 13 (Knuth's answer to one of those exercises;
  Kulikov, Pechenev and Slezkin; the repository `wevial/mod3-6-circuit-size`), "all equal" in 9 (Schnorr 1976).
- **One published value raises 4 of the lower bounds.** Knuth's figure of smallest circuits for five inputs gives 11
  gates for the function that is true on 1, 3 or 4 of 5, where our own run proved only that 9 do not suffice and
  found a circuit of 11. With Stockmeyer's inequality (two gates more than a restriction, `step` in the goal) that
  gives at least 13 for 4 of the 14, marked in the table. The goal counts it, as it counts Knuth's other
  five-input sizes, and says that it has no proof of the 11 in Lean. The first version of the problems did not
  count it and asked four questions that it answers; a reviewing program caught that before anything was published.
- The smallest published circuit for "at least 3 of 6" has 13 gates, which is also the size in our table.

## What was read

Opened and read: the public drafts of Knuth's Sections 7.1.2 (figures of smallest circuits for four and five inputs,
the exercises on symmetric functions and their answers) and 7.2.2.2 (the exercises on optimum circuits and their
answers), and the errata lists as of April 2026; Kulikov, Pechenev and Slezkin, arXiv 2102.12579; the whole repository
`alexanderskulikov/circuit_improvement`, every small circuit file of which was evaluated; the repositories
`wevial/mod3-6-circuit-size`, `keithadler/circuit-lean`, `santy-gegenschatz/gate-elimination-lean`,
`vzhn/mod-circuit-sat`, `SPbSAT/cirbo` and the benchmark sets of the IWLS contests of 2022 to 2024; S. Ma's Zenodo
record on counting modulo 4; two papers of Costamagna, Mishchenko and De Micheli with tables for symmetric functions,
whose six-input row is a heuristic's output and gives upper bounds only; Kulikov's DATE 2018 paper; Kojevnikov, Kulikov
and Yaroslavtsev (SAT 2009), which stops at five inputs; arXiv 2412.14933, 2509.13966, 2603.24319 and 2503.19103;
Wegener's book, Section 5.4; Zwick 1991.

Searched by keyword: the web, GitHub repositories, Zenodo, the OEIS (also by the number sequences of our table),
arXiv, and the lists of papers that cite Kulikov, Pechenev and Slezkin and Demenkov and others.

## What was not read

Stockmeyer 1977 and Schnorr 1974 and 1976 (behind a paywall or a bot check; known through Knuth, Wegener and later
papers); Demenkov, Kojevnikov, Kulikov and Yaroslavtsev, IPL 2010; Reichl, Slivovsky and Szeider, AAAI 2023; the
printed volumes of Knuth (the drafts and the errata were used); the contents of repositories whose descriptions do
not mention such results, because GitHub's code search needs an account.

## How far this goes

It is a search, not a proof that nothing exists. What it could miss: a thesis, slides or a file inside a repository
that no description points to; work of the last weeks, when several repositories and records on small circuits
appeared; and the sources not read. The authors of the largest public collection of such circuits were asked on the
same day: https://github.com/alexanderskulikov/circuit_improvement/issues/13. Their answer, or the lack of one, will be added here.

Until then a result on one of these 14 is a candidate: we know of no earlier one as of 2026-12-02, and say no more
than that.
