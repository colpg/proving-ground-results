# Has an open question been answered somewhere else?

Made by `tools/elsewhere.py page` from `sourcing/watch.json` and `sourcing/elsewhere_baseline.json`. A program reads each place below
every day ([its runs](https://github.com/colpg/proving-ground-results/actions/workflows/elsewhere.yml) show when it last ran) and fails, and
opens an issue, when a place shows something other than what the maintainer last read there. That says there is something to read, and
no more. An answer that is published in none of these places will not be seen here.

Questions whose record has a keeper with a table are compared with that table by the goal's own repository, every day:
degree-diameter, schur-numbers, snakes-and-coils, circuit-records, mod3 and sorting-networks each have a workflow `sources` for it.

| Goal | Problems | Place | What it is watched for | As the maintainer last read it | Read on |
| --- | --- | --- | --- | --- | --- |
| latin-balance | all its open questions | Left to Solve, the record of the same question | a merged proof there, or a step that settles one of the orders offered here | open there; 4 steps filed, 1 of them proved | 2026-12-03 |
| latin-balance | all its open questions | arXiv, the newest papers that name Latin squares or rectangles and imbalance | a paper that gives squares for larger orders, or a construction for every order | newest: 2611.06003 How Unbalanced Must a Latin Rectangle Be?; 2603.08322 Agentic Neurosymbolic Collaboration for Mathematical Discove | 2026-12-03 |
| target-sums | all its open questions | OEIS A400065, the least number of classes for each target | new terms, or a comment that says where three classes stop sufficing | revision 9 of 2026-11-24, 95 terms | 2026-12-03 |
| target-sums | all its open questions | the Erdős problems site, problem 360 | a comment or a claimed proof about small values | the page shows: Comments (0) Proof claims (0) | 2026-12-03 |
| target-sums | all its open questions | arXiv, the newest papers on one-colour subset sums | a paper on the threshold for three colours | newest: 2104.14766 Subset sums, completeness and colorings; 1205.0631 Expanders graphs and sieving in combinatorial structures | 2026-12-03 |
| circuit-records, symmetric-circuits, three-of-six | all its open questions | the repository of Kulikov, Pechenev and Slezkin's circuit collection | a smaller circuit, or a new exact size, for a function a problem here asks about | newest commit 451e420 of 2026-03-31 | 2026-12-03 |
| circuit-records | `thr3_7_le_16`, `ex3_7_le_15`, `thr4_8_le_20` | issue 12 of that collection, where its keepers were told of the circuits found here | the keepers' answer | open, 1 comment(s) | 2026-12-03 |
| symmetric-circuits | all its open questions | issue 13 of that collection, where its keepers were told of the six-input circuits | the keepers' answer | open, 1 comment(s) | 2026-12-03 |
| symmetric-circuits, three-of-six, circuit-records | all its open questions | arXiv, the newest papers on circuits for symmetric Boolean functions | an exact size or a smaller circuit for a function of six or seven inputs | newest: 2610.25315 Exact quantum Hamming-weight computation at optimal depth an; 2008.06478 Quantum advantage for computations with limited space | 2026-12-03 |
| latin-balance | all its open questions | GitHub, repositories found for the words latin square imbalance | a repository with squares or a construction; one of 1 December 2026 held every order up to 79 | 1 repositories: Trlstanc/latin-square-imbalance | 2026-12-03 |
| latin-balance | all its open questions | GitHub, repositories found for the words spatially balanced latin square | the same question under its older name | 3 repositories: Matthias-Carre/MatthiasCarre_SBLS, Youndyes/Spatially-Balanced-Latin-Square-SBLS-Bensallah, tranthanhnhu/SpatiallyBalancedLatinSquare_SBLS | 2026-12-03 |
| symmetric-circuits, three-of-six, circuit-records | all its open questions | GitHub, repositories found for the words circuit size symmetric boolean functions SAT | a repository with exact sizes or smaller circuits for six or seven inputs | 0 repositories: none | 2026-12-03 |
