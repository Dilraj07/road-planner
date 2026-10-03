# Displacement-aware reblocking — starter kit

Everything needed to start the project in Claude Code.

## Start
1. Unzip, `cd` into the folder, run `claude`. Claude Code reads `CLAUDE.md` automatically.
2. `pip install -r requirements.txt && python -m pytest -q tests && python src/run_demo.py`
3. Ask Claude: *"Read CLAUDE.md and docs/PLAN.md, then tell me this week's tasks."*

## Contents
| Path | What it is |
|---|---|
| `CLAUDE.md` | Project brain: question, results, rules, code map. Read first. |
| `docs/PLAN.md` | 16-week plan, gates and pivots, roles, venues and deadlines |
| `docs/CLAIMS.md` | Exact novelty wording, forbidden phrases, must-cite list, open checks + search log |
| `docs/DATA.md` | Verified data stack, licences, recovered coordinate systems, risks |
| `docs/COMPUTE.md` | Compute budget, Kaggle per-run times, environment log |
| `docs/TSINGHUA_SETUP.md` | How to run the DRL baseline; what the patch fixes |
| `docs/TRAINING_LAPTOP.md` | Step-by-step DRL training on a Windows laptop (`tools/setup_drl.ps1`, `tools/train_drl.ps1`) |
| `src/reblock_core.py` | Working pipeline: tessellate → graph → displacement → Steiner sweep (tested 3.11/3.12) |
| `src/run_demo.py`, `tests/` | Demo and tests |
| `notebooks/kaggle_drl_train.ipynb` | Kaggle notebook: trains the DRL baseline and exports its plan (Save Version, CPU) |
| `patches/tsinghua_fixes.patch` | Fixes 4 blockers + 1 opt-in speedup in the Tsinghua repo (verified) |
| `tools/` | `kaggle_check.sh`, `env_probe.py` (times the Tsinghua environment on CPU) |
| `.claude/commands/` | Slash commands: `/weekly`, `/novelty-check`, `/gate` |
| `research/` | Decision report (authoritative) + 8 research notes with sources |
| `reference/` | Earlier Phase 1 dossier and validation report (PDF). Where they differ, the research report wins. |

## Urgent this week
- AAAI-27 Undergraduate Consortium closes **5 Oct 2026** (individual application).
- Email SDI, the Brelsford group and the SCIP-Jack maintainer (permissions and licence take weeks).
- Agree the project framing with your mentor before week 1.
