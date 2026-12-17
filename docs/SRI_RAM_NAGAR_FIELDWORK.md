# Sri Ram Nagar field checks

Open `reports/sri_ram_nagar_fieldwork/sri_ram_nagar.gpkg` in QGIS. Use the `study_boundary`, `building_reference` and `mapped_street_reference` layers for orientation. The map uses a frozen footprint and street snapshot. Check it against what is visible on the ground before editing the survey layers.

## First visit

1. Start with `review_points` where `priority` is `first_visit`. Check proposed street contacts and failed entry turns. At each contact, measure the narrowest usable width, record the maximum grade, and note drains, steps, walls, gates, or level changes. For a proposed vehicle route, record where it could continue, exit, or turn around.
2. Check where mapped streets cross footprints. Identify whether the street geometry, roof geometry, or current site condition explains the crossing. Trace the observed route on `observed_streets` and connect it to the verified existing street outside the pilot area. Keep different grade levels disconnected in the geometry.
3. Label `building_reference` with `building_id`. For each observed door, trace the approach from the door to the usable route. Record the building ID. If a traced door cannot be matched to its reference footprint, keep the observation pending for review.

## Editable layers

| Layer | What to capture |
| --- | --- |
| `observed_streets` | One line per observed segment, plus narrowest `usable_width_m`, maximum absolute `max_grade_pct`, and `surface`. Confirm the route and its links before accepting it. |
| `entrance_approaches` | A LineString starting at the door with the corresponding `building_id`. The start must match its unique reference footprint boundary within 0.25 m. |
| `protected_lines` | Protected drains, walls, or utilities represented as lines. |
| `protected_areas` | Protected areas and any required setbacks represented as polygons. |
| `permitted_works` | Confirmed polygons where works are allowed, including permitted street tie-ins. Record the source decision in `approval_ref`. |

Use `review_status` values `pending`, `accepted`, or `blocked`. Fill `observed_date` in `YYYY-MM-DD` format for accepted observations. The planner uses accepted geometries. `review_points` is a checklist; trace the actual line or polygon in the applicable layer for the planner to use it. Keep names and other personal details out of the package.

## Validate and rerun

```powershell
$survey = 'reports/sri_ram_nagar_fieldwork/sri_ram_nagar.gpkg'
python tools/reporting/03_run_sri_ram_nagar_pilot.py --field-survey $survey --check-survey --vehicle-profile mini_fire_tender
python tools/reporting/03_run_sri_ram_nagar_pilot.py --field-survey $survey --vehicle-profile mini_fire_tender --out reports/sri_ram_nagar_survey_run
```

Replace the illustrative profile once the service vehicle is agreed. The check reports which street segments meet the chosen envelope width and how much of that network connects to an accepted street outside the study boundary. The rerun uses that connected network as its starting point and matched, accepted approaches as walking targets. Buildings without entrance evidence remain unknown. If the permitted works layer has no accepted geometry, the output lacks a surveyed land envelope. Review grades, surfaces, legal passage, drainage and actual vehicle movements before advancing any alignment.

To regenerate a clean package for another reviewer, use `python tools/reporting/05_sri_ram_nagar_fieldwork.py --out <new-file.gpkg>`. Keep the edited package as the record of the field visit.
