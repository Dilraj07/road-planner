# Publication constraints and clearances: what could stop or slow publication, and what does not

Research date: 2026-10-07 (Claude, WebSearch/WebFetch + local files). Labels: **VERIFIED** = read on an official or
primary page (or a local file); **REPORTED** = secondary source (news, law-firm summary); **UNVERIFIED** = not
confirmed. Plan built on these findings: `docs/ROADMAP.md`.

---

## Q1. Does building on Tsinghua's code and paper restrict publication?

### Takeaway
No. The code is MIT-licensed, India's rule on Chinese institutions covers formal agreements only, and US export
rules do not apply to published research. The one real limit is the windows' missing data licence: use them, cite
them, publish metrics, never re-host the geometry (already CLAUDE.md rule 5).

### Cited Findings
- **Licence (VERIFIED, local clone at a3d86fb):** `road-planning-for-slums/LICENSE` reads "MIT License /
  Copyright (c) 2023 FIB LAB, Tsinghua University". MIT permits use, modification, publication and redistribution,
  on condition that the copyright and permission notice is included in "all copies or substantial portions of the
  Software". `patches/tsinghua_fixes.patch` contains lines of their code → ship their notice with it (`patches/NOTICE`).
- **Window data (VERIFIED, `docs/DATA.md`):** `pretreatment/data/*.shp` and `data/*.mg` carry no data licence; they
  derive from Brelsford et al. 2018 / SDI layouts (Brelsford's repo: licence blank, Epworth credited to SDI).
- **India's rule on Chinese institutions (REPORTED):** in Oct 2019 the UGC told all universities, including private
  ones, that "prior approval of the Ministry of Home Affairs (MHA) and the Ministry of External Affairs (MEA) must be
  taken ... before signing of MoUs/educational exchange programmes/agreements/joint declarations of intent/letters of
  intent with Chinese institutions/universities". — [Careers360](https://news.careers360.com/ugc-universities-mha-mea-clearance-must-for-collaboration-chinese-institutions);
  [Deccan Herald](https://www.deccanherald.com/amp/story/india%2Findia-restricts-its-varsities-to-tie-up-with-china-765630.html);
  [Eastern Mirror](https://www.easternmirrornagaland.com/mha-mea-nod-must-for-mou-with-chinese-institutes-ugc)
- **US Entity List:** our searches did not confirm whether Tsinghua University is listed (UNVERIFIED). It does not
  matter here: the US Export Administration Regulations exclude published information and publicly available
  open-source code (15 CFR §734.7), and nothing is exported to Tsinghua.

### Inferences
- Using public MIT code, citing the KDD 2023 paper, benchmarking against it and publishing results needs no
  approval. No MoU, data-sharing agreement, joint project or co-authorship with Tsinghua is planned. If one is ever
  proposed, it goes through RVCE and needs MHA/MEA clearance first.
- A plain email asking the authors a factual question about their code is not an agreement. If in doubt, copy the mentor.
- R1 does not depend on re-hosting their data: the paper reports metrics, and readers fetch the windows from the
  Tsinghua repository themselves (public since 2023).

---

## Q2. Indian rules on maps and geospatial data

### Takeaway
No approval is needed. Since February 2021, Indian entities may collect, produce and publish geospatial data and maps
of any accuracy within India, except attributes on a "negative list" (sensitive locations). Slum footprints, street
blocks and planned access roads are not sensitive attributes.

### Cited Findings
- DST, "Guidelines for acquiring and producing Geospatial Data and Geo-spatial Data services including Maps",
  15 Feb 2021 (REPORTED, law-firm summaries): "no requirement for prior approval, security clearance, license or any
  other restrictions on the collection, generation, preparation, dissemination, storage, publication ... of geospatial
  data and maps within India", subject to the negative lists. — [Mondaq](https://mondaq.com/india/corporate-and-company-law/1039356/new-guidelines-on-liberalisation-of-acquisition-and-production-of-geospatial-data);
  [Khaitan & Co](https://khaitanco.com/thought-leaderships/New-Guidelines-on-Liberalisation-of-Acquisition-and-Production-of-Geospatial-Data);
  [Nishith Desai](https://www.nishithdesai.com/research-and-articles/hotline/technology-law-analysis/maps-and-geospatial-data-in-india-regime-liberalized-4678)

### Inferences
- Keep figures at slum or ward scale. Do not draw India's national outline. A locator map, if ever needed, must use
  the Survey of India boundary (the legal rules for external boundaries were not researched here: UNVERIFIED).

---

## Q3. Data licences for the public Bengaluru benchmark

### Takeaway
Releasable under ODbL with attribution (share-alike), as planned. Source licences are in `docs/DATA.md`:
VIDA footprints ODbL 1.0; OpenStreetMap ODbL; Google Open Buildings CC BY 4.0 or ODbL; WorldPop CC BY 4.0;
BBMP slum polygons labelled "Other (Public Domain)" on OpenCity (contents still to be checked).

### Cited Findings
- Google Open Buildings is shared under "CC BY-4.0 and ... ODbL v1.0 ... to make the data compatible for ingestion by
  those working with ODbL-licensed datasets". — [Open Buildings](https://sites.research.google/open-buildings/)

### Inferences
- The derived benchmark (blocks, footprints, terminals, best-known plans) is a derived database of ODbL sources →
  release it under ODbL with "© OpenStreetMap contributors" and VIDA/Google/Microsoft attribution.
- Do not mix in the Integrated Design Bengaluru map (CC BY-NC 2.0) or anything from the Tsinghua/Brelsford windows.

---

## Q4. Ethics: could the outputs harm the people they describe?

### Takeaway
Yes, if published carelessly. A layer that says "these structures would sit inside a new road" could be read as a
demolition list. The established mitigation is to aggregate, to frame the work as costing in-situ access (the
alternative to relocation), and to involve residents' organisations before any public, slum-level release.

### Cited Findings
- Labelling places as informal can expose residents to exclusion or eviction; responsible practice includes reducing
  spatial resolution (e.g. 100 × 100 m cells), aggregating to administrative units and removing precise locations.
  — [Responsible AI for Earth Observation, arXiv 2405.20868](https://arxiv.org/pdf/2405.20868)
- FRAME-PRO, a framework for the responsible and accountable mapping of deprived urban areas (Oluoch, PhD thesis,
  University of Twente/ITC, April 2025). — [Univ. Twente](https://research.utwente.nl/en/publications/frame-pro-framework-for-the-responsible-and-accountable-mapping-o/)
- Re-blocking succeeds when government and community work together. Rushed participation and too-small allocated
  spaces led to re-densification (Jàmbá 18(1), 2026, doi 10.4102/jamba.v18i1.2017; two re-blocked settlements,
  84 focus-group participants). — [OpenAlex record](https://api.openalex.org/works?filter=title.search:re-blocking%20project%20longevity%20fire-risk)

### Inferences
- Publish per-slum results only as distributions or aggregates in the paper; never publish per-building "hit" flags
  for real Bengaluru slums. The benchmark ships instances and the evaluator; plans are reproduced by the code.
- The work uses only public remote-sensing data and no human subjects, so no ethics-committee approval is needed. Any
  interview or field visit would change that: ask RVCE's ethics committee first.

---

## Q5. Travel, visas, fees and preprints: the practical blockers

### Takeaway
These, not novelty or China, are the real risks. KDD needs an author in San Jose, and US visitor-visa appointments
in India currently take 6.5–12 months. CUPUM conference papers need an author in Sydney, while posters may be
presented virtually. ACM papers carry an article fee unless RVCE is in ACM Open. First-time arXiv submitters now need
an endorser.

### Cited Findings
- **KDD 2027 D&B (VERIFIED, CFP):** "Every accepted paper must be presented at the conference"; papers need "Full
  Conference (5-day) registration, at the standard (non-student) in-person rate"; single-blind review; APC (2027
  subsidised) "$500 ... for ACM/SIG members", "$750 ... for non-members" for authors from institutions not in ACM
  Open; "Waivers are rare". The February-cycle dates are not yet published. — [KDD 2027 D&B CFP](https://kdd2027.kdd.org/datasets-and-benchmarks-track-call-for-papers/)
- **ACM Open discounts (REPORTED):** authors in lower-middle-income countries (India is listed) get 50% off
  applicable APCs. Whether this stacks with the 2027 subsidised rate is UNVERIFIED. RVCE's ACM Open membership is
  UNVERIFIED (check the participants list). — [ACM lower-middle-income list](https://www.acm.org/publications/policies/lower-middle-income-countries);
  [ACM Open participants](https://libraries.acm.org/acmopen/open-participants)
- **US B1/B2 appointment waits (REPORTED, Sep 2026):** Hyderabad 12 months, Mumbai 11.5, New Delhi 10, Chennai 7.5,
  Kolkata 6.5. Expedited appointments are for emergencies, not routine travel. — [Aviation A2Z, 25 Sep 2026](https://aviationa2z.com/index.php/2026/09/25/us-visa-delays-hit-indian-travelers-as-visitor-appointments-reach-12-months/);
  [Indian Eagle](https://www.indianeagle.com/traveldiary/us-b1-b2-visa-wait-times-india-2026-city-wise/)
- **CUPUM 2027 (VERIFIED, call):** "At least one author of an accepted submission must register for, and attend the
  conference" (Sydney, 5–10 Jul 2027); posters are presented "both virtual and in person"; registration opens
  23 Feb 2027; fees in AUD, not yet set. Conference papers go to an online proceedings repository (indexing not stated). — [CUPUM 2027 call](https://conference.unsw.edu.au/en/cupum-2027/call-for-submissions)
- **Canada visitor visa (REPORTED):** about 29 days for Indian applicants in mid-September 2026 (relevant to AAAI-27
  workshops in Montréal). — [Business Today, 19 Sep 2026](https://www.businesstoday.in/nri/story/canada-visa-processing-indians-get-faster-visitor-visas-super-visa-wait-hits-70-days-556582-2026-09-19)
- **NeurIPS 2027:** Europe, city not yet announced (REPORTED from the NeurIPS future-meetings listing). — [NeurIPS future meetings](https://neurips.cc/Conferences/FutureMeetings)
- **Travel money:** ACM India and IARCS jointly offer partial travel grants to students and faculty from India who
  present papers at premier international conferences. — [ACM India conferences](https://india.acm.org/conferences/about)
- **arXiv (REPORTED):** from 21 Jan 2026 an institutional email no longer qualifies a first-time submitter for
  endorsement in any category; an established arXiv author must endorse. — [CASRAI summary](https://casrai.org/news/arxiv-2026-endorsement-english-ai-policy-changes);
  [arXiv endorsement help](https://info.arxiv.org/help/endorsement.html)

### Inferences
- If KDD 2027 stays a target, the presenting author must book a US visa appointment in October 2026, before the paper
  is even written. Otherwise use venues with virtual options or easier visas: journals (no travel), CUPUM poster
  (virtual), AAAI-27 workshops (Canada, ~1 month), NeurIPS 2027 E&D (Europe, Schengen).
- Ask the mentor now to (a) check RVCE's ACM Open status, (b) find an arXiv endorser (any faculty member with arXiv
  papers in cs.* or physics.soc-ph), (c) look for RVCE travel funding before any in-person venue is chosen.

---

## Q6. Venue updates since `venues_deadlines.md` (30 Sep)

- **AAAI-27 workshops (VERIFIED, AAAI call):** author submissions due **20 Nov 2026**, notification 2 Dec 2026,
  workshops 22–23 Feb 2027 (Montréal). The accepted-workshop list was not found. AAAI-25 had "AI for Urban Planning"
  and "AI for Public Missions" workshops, so a matching workshop is plausible. — [AAAI-27 workshops call](https://aaai.org/conference/aaai/aaai-27/workshops-call/)
- **KDD 2027 February cycle:** still unpublished (ESTIMATE ~1/8 Feb 2027 stands).
- **IJCAI-27 AI4SG:** no 2027 call yet (ESTIMATE ~12/19 Jan 2027 stands; needs a stakeholder partner).

---

## Q7. Novelty scan, 7 Oct 2026 (log rows added to `docs/CLAIMS.md`)

| Source | Result |
|---|---|
| OpenAlex citers of Zheng et al. (W4378776022) | still 16, unchanged since 4 Oct |
| OpenAlex citers of Brelsford 2017 + 2018 since 2025-06 (23 works) | none plans streets or counts structures; cite Jàmbá 2026 re-blocking fire-risk study for D |
| OpenAlex citers of Soman 2020 since 2025-06 (7 works) | none plans new access networks |
| CityPlanner, arXiv 2609.09578 (Beihang, 9 Sep 2026) | LLM sandbox agent; road construction on OSM tiles in China; baselines GRASP/SA/ALNS, PPO variants, LLM agents; **no** slums, Steiner/MST/exact baseline, or displacement. Not A–D; related work for learned planners |
| USTBench, arXiv 2505.17572 | LLM urban-agent benchmark; no slum task in abstract. Not A–D |
| arXiv 2601.21212 (LLM-generated synthetic road networks) | formal cities. Not A–D |
| "Morphogenesis of street networks in informal settlements", URBAN DESIGN Int. 2026 | morphology, no planning. Not A–D |
| Okyere, Lu & Brunn, arXiv 2508.12872 (open building datasets, 5 cities) | Accra and Caracas "may be under-represented"; no Indian city. Cite for the footprint-quality caveat |
| Benchmark-dataset search (street-access planning instances from informal settlements) | none found; candidate claim E logged as proposed |

---

## Q8. Exact solving

- SCIP-Jack has been part of the SCIP Optimization Suite since SCIP 3.2 and is the leading exact Steiner solver
  ([SCIP Opt Suite 8.0 report](https://arxiv.org/pdf/2112.08872); [scipjack.zib.de](https://scipjack.zib.de/)). Its
  current licence could not be confirmed (scipopt.org returned HTTP 429): UNVERIFIED.
- It is no longer on the critical path. With the bidirected flow formulation (`src/exact_steiner.py`, 7 Oct), HiGHS
  proves the shortest-network optimum on CapeTown2 and india in under 15 minutes. The undirected version left 14–16%
  gaps after 10 hours on Kaggle.
