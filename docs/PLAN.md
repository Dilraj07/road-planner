# Rolling Journal Submission Plan (EPB / CEUS)

Following the successful Footprint Audit and methodological upgrades (Intelligent Offset Buffers, Network Reach), the project has pivoted from space-constrained conference submissions to a high-impact rolling journal submission (Environment and Planning B: Urban Analytics and City Science, or CEUS). This allows for a deeper exploration of the methodology, comprehensive sensitivity analyses, and a detailed critique of existing reinforcement learning approaches.

## Status Updates
* **Week 6 Footprint Audit:** ✅ **COMPLETE**. Bengaluru audit confirmed that physical/geometric footprint displacement is the only viable metric, as matching satellite footprints to household counts is highly inconsistent (e.g., 0.13 to 1.23 footprints per household).
* **Methodology:** ✅ **UPGRADED**. Pipeline now utilizes Intelligent Offset Buffers (left/right/centered) and exact Network Reach metrics.
* **Exact solver (7 Oct):** ✅ R1 shortest networks proven optimal on all four windows (bidirected flow formulation, seconds per window); fewest-structures plans carry certified gaps in `results/r1/r1_windows.csv`.
* **Detailed tasks, publication constraints and open decisions (7 Oct):** `docs/ROADMAP.md`; evidence in `research/notes/publication_constraints.md`.

## Revised Roadmap

| Phase | Focus | Deliverable |
|---|---|---|
| **Phase 1: Baselines & Benchmarks** | Run the upgraded pipeline on Tsinghua windows. Compare exact Steiner trees against DRL numbers. | `results/r1` populated. Draft the "Limitations of DRL" section. |
| **Phase 2: Geographic Generalizability** | Run the pipeline across diverse morphologies (Bengaluru, India & Freetown, Sierra Leone). | `results/r3` populated. Demonstrate pipeline robustness. |
| **Phase 3: Sensitivity Analyses** | Log-spaced $\lambda$ sweeps, varying road widths (3m to 6.1m), and footprint source comparisons. | Core Results section of the journal paper, populated with trade-off curves. |
| **Phase 4: Manuscript Drafting** | Structure the journal paper (EPB/CEUS format). Focus on the "Intelligent Offset" and "Geometric Displacement" arguments. | Complete manuscript draft. |
| **Phase 5: Submission** | Final faculty review, open-data packaging (ODbL), and formal submission. | Submitted manuscript. |

## Roles
- **Pipeline & Infrastructure:** Handles Steiner optimizations, offsets, and large-scale batch runs on Kaggle/local.
- **Data & Auditing:** Manages VIDA/OSM ingestion, footprint validation, and metadata (Croissant).
- **Writing & Synthesis:** Translates computational outputs into the core academic arguments (Geometric displacement vs. population displacement).

## Venues
* **Primary Target:** Environment and Planning B (EPB) / CEUS (Rolling submission, no strict deadline, high impact for urban data science).
* **Secondary Targets (if desired):** NeurIPS 2027 Evaluations & Datasets (May 2027), CUPUM 2027 (Feb 2027).
* **Constraints (researched 7 Oct):** journals need no travel or fees (EPB charges none; CEUS has a free subscription route). CUPUM papers need an author in Sydney (posters may be presented virtually). NeurIPS 2027 is in Europe. KDD would need an author in San Jose (US visa waits in India: 6.5–12 months). arXiv preprints now need an endorser. Details: `docs/ROADMAP.md` section 5.
