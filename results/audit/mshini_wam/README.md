# Mshini Wam historical pilot

The 2011 planner inputs and 2013 reference are first-pass orthophoto traces. The 2013 design is held out of the planner inputs. Each traced roof patch may include more than one structure. The pilot window is a subset of the site.

The 2013 screen uses illustrative vehicle dimensions and sampled roof edges. It does not verify grades, obstructions, an exit, or turnaround. Independent review of the traces remains pending.

## Reproduce

The `imagery` array in `pilot_results.json` records the City of Cape Town imagery requests, bounding boxes, and filenames. Save that array as `reports/site_screen/mshini_wam/imagery_sources.json`. Retrieve each image via its `request_url` and save it as a PNG under its recorded filename in the same directory, without changing the pixel dimensions. The source imagery is not distributed here.

```powershell
python tools/reporting/replay_mshini_wam.py
python tools/reporting/replay_mshini_wam.py --vehicle-width 3 --out results/audit/mshini_wam/compact_3m
python tools/reporting/check_mshini_observed_route.py
```

City of Cape Town orthophotos © City of Cape Town. Check the source terms before reproducing the aerial images outside local review.
