# 16-week plan with gates

Week 1 starts Monday 5 Oct 2026. In week 0, draft the paper abstract with XX placeholders for every
number — every task afterwards fills a placeholder or is out of scope.

**Re-baselined 7 Oct 2026 (week 1):** most pipeline items of weeks 3–5 are already done (real-data loader,
distinct-building penalty, 45 m reach, R1 adapter, exact solver with proven R1 optima, 92 Bengaluru slums). The
week-by-week tasks, venue strategy and publication constraints now live in `docs/ROADMAP.md`. The gates and pivots
below are unchanged.

| Weeks (dates) | Deliverable | Gate → pivot if it fails |
|---|---|---|
| 0 (30 Sep–4 Oct) | AAAI-27 Undergraduate Consortium applications (closes **5 Oct**); emails to SDI (info@sdinet.org), Brelsford group, SCIP-Jack maintainer; placeholder abstract | — |
| 1–2 (5–18 Oct) | Close every item in `CLAIMS.md` "Still unverified"; record Kaggle `nproc`, RAM, Python; freeze claim sentences; apply Tsinghua patch and start a smoke run | **Novelty gate:** if someone already counts structures in a road-width buffer for informal-settlement access networks → B/C become "extends X", lead with A + Bengaluru data. If learned-vs-Steiner on Zheng's windows exists → A becomes a reproduction, B leads. Project continues either way. |
| 3–5 (19 Oct–8 Nov) | Steiner pipeline on real data; distinct-building counter; log-spaced λ sweep; 45 m reach metric; HiGHS optima for ≤20 terminals; fronts on 4 windows + Epworth_Before; DRL runs launched, smallest window first | **Pipeline gate (wk 5):** no fronts on all windows + Epworth_Before → R3 shrinks to Freetown only |
| 4–6 (26 Oct–15 Nov) | Bengaluru pull (VIDA, OSM, BBMP, KSDB), blocks + k; Freetown pull; footprint audit of 3 slums vs imagery and KSDB household counts | **Data gate (wk 6):** footprint sources differ >2× in building count or visibly merge shack rows → Bengaluru becomes a sensitivity case; Freetown + Monrovia carry R3 |
| 6–7 (9–22 Nov) | First DRL run on the 54-node Epworth window, compared to paper numbers | **RL gate (wk 7):** not finished or not reproducing → stop retraining; score Steiner against published DRL numbers; report the reproduction gap as a finding |
| 8 (23–29 Nov) | R1 table and R2 fronts final; all figures populated; related work written | **Midpoint gate:** R1/R2 not final → switch to the fallback shape |
| 9–11 (30 Nov–20 Dec) | R3 at 3, 3.7, 4, 6, 6.1 m, k ≤ 2 and k = 1; residents in right-of-way; footprint-source and buffer-offset sensitivity; exact-optimum sample | Cut widths before cutting cities |
| 12–13 (21 Dec–3 Jan) | 4-page workshop cut; full draft; dataset packaged (ODbL + Croissant metadata) | WWW workshop (4 Jan) only if a matching workshop is listed |
| 14–15 (4–17 Jan) | Faculty review and revision | IJCAI AI4SG only with a written partner confirmation |
| 16 (18–24 Jan) | **Finish line:** manuscript frozen; code + data public; CUPUM abstract drafted | Submit: ICLR workshop (if matching) → KDD D&B (~8 Feb) → CUPUM (12 Feb) |

## Fallback shape (if the data gate fails or the team is 2 people)
No new city data. R1 + R2 on the four windows plus full Brelsford layers (Epworth_Before 5,918 plots,
Phule Nagar 1,178, Cape Town 536 + 431). One DRL retrain on the smallest window. Venues: ICLR workshop,
CUPUM, NeurIPS 2027 Evaluations & Datasets (~May 2027). Cannot release a dataset (no licence).

## Roles
- 4 people: RL + windows · classical pipeline · data · writing + novelty (owns weeks 1–2).
- 3 people: merge writing into the pipeline role.
- 2 people: fallback shape from day one.

## Venues (confirmed vs estimate)
| Venue | Deadline | Status |
|---|---|---|
| AAAI-27 Undergraduate Consortium | 5 Oct 2026 | closed |
| AAAI-27 workshops (Montréal, 22–23 Feb) | 20 Nov 2026 | confirmed generic date; workshop list not yet found; Canada visa ~1 month |
| WWW 2027 workshops | 4 Jan 2027 | confirmed; list not out |
| IJCAI-27 AI for Social Good | ~12/19 Jan 2027 | estimate; needs stakeholder partner |
| ICLR 2027 workshops | late Jan–early Feb 2027 | estimate; non-archival |
| KDD 2027 Datasets & Benchmarks (Feb cycle) | ~1 Feb abstract / ~8 Feb paper | cycle confirmed, date estimate; needs an author in San Jose (US visa wait 6.5–12 months), standard registration, APC $500/$750 unless RVCE is in ACM Open |
| **CUPUM 2027** | **12 Feb 2027** | **confirmed**; papers need an author in Sydney, posters may be virtual |
| ACM COMPASS 2027 | ~mid/late Mar 2027 | estimate |
| NeurIPS 2027 Evaluations & Datasets | ~4/6 May 2027 | estimate; welcomes negative results |
| Environment and Planning B (incl. Urban Data/Code) | rolling | no fees |
Avoid KDD Applied Data Science (desk-rejects undeployed work).
