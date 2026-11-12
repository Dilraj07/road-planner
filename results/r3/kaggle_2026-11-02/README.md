# Freetown R3 results (Kaggle, 2 Nov 2026)

Scope: all eligible street blocks in an approximate bbox (-13.295, 8.42, -13.17, 8.51), not the verified city boundary.
1,603 blocks loaded, 1,203 eligible (not edge blocks, 3 to 600 footprints). 236,354 VIDA footprints downloaded for
the bbox, 236,228 of them inside a street block.
Widths 3, 3.7, 4, 6, 6.1 m, lambda in {0, 1, 10, 100}. Configs: k1_centred, k2_centred, k1_best.

Provenance: Version 1 solved everything except block 1300 at k <= 2 (Steiner KeyError on a component with no terminal).
After the guard in `src/reblock_core.py` (`steiner_tree`), Version 2 resumed from Version 1's output and solved it. All
other rows are byte-identical between the two versions. Code commit: 57430f1.

Coverage by block count (never dropped or patched):
- k1_centred, k1_best: 1,200 of 1,203 solved; blocks 947, 1162, 1300 `unconnected` (a terminal has no path to the street).
- k2_centred: 1,201 of 1,203 solved; blocks 947, 1162 `unconnected`.
- `freetown_*_connect.csv`: a separate second pass over only those blocks with one straight connector edge per cut-off
  component (METHOD CHANGE, not yet agreed with the team). Connectors are 0.9, 13.2 and 2.5 m long (blocks 947, 1162,
  1300), so the two treatments differ little. The main CSVs keep these blocks unresolved.

Coverage by footprints (`freetown_coverage.json`, written by `scripts/analyze_freetown.py`):
- The 1,203 eligible blocks hold 88,378 of the 236,228 footprints in street blocks (37.4 %). The rest lie in edge
  blocks or in blocks with more than 600 (or fewer than 3) footprints, which were not analysed.
- Solved blocks hold 87,538 footprints at k = 1 (37.1 %) and 88,106 at k <= 2 (37.3 %).
- Always state footprint coverage next to block coverage: "1,200 of 1,203 eligible blocks" is not "most of the bbox".

`freetown_summary.json` field `time_hours` (0.18) is the Version 2 resume run only, not the total run time.
