# Freetown R3 results (Kaggle, 2 Nov 2026)

Scope: all eligible street blocks in an approximate bbox (-13.295, 8.42, -13.17, 8.51), not the verified city boundary.
1,603 blocks loaded, 1,203 eligible (not edge blocks, 3 to 600 footprints), 236,228 VIDA/OSM footprints.
Widths 3, 3.7, 4, 6, 6.1 m, lambda in {0, 1, 10, 100}. Configs: k1_centred, k2_centred, k1_best.

Provenance: Version 1 solved everything except block 1300 at k <= 2 (Steiner KeyError on a component with no terminal).
After the guard in `src/reblock_core.py` (`steiner_tree`), Version 2 resumed from Version 1's output and solved it. All
other rows are byte-identical between the two versions. Code commit: TO FILL (the code is not committed yet).

Coverage by block count (never dropped or patched):
- k1_centred, k1_best: 1,200 of 1,203 solved; blocks 947, 1162, 1300 `unconnected` (a terminal has no path to the street).
- k2_centred: 1,201 of 1,203 solved; blocks 947, 1162 `unconnected`.
- `freetown_*_connect.csv`: a separate second pass over only those blocks with one straight connector edge per cut-off
  component (METHOD CHANGE, not yet agreed with the team). Connectors are 0.9, 13.2 and 2.5 m long (blocks 947, 1162,
  1300), so the two treatments differ little. The main CSVs keep these blocks unresolved.
