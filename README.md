# WindRunner airstrip screen

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near a wind farm,
plus an LLM layer that explains the results, an agent that tunes the screen toward a goal, a small
digital thread that connects requirements and a system model to the screen, and a machine-learning
surrogate model trained on the screen's own runs.

The requirements and system model are illustrative, written for this demo. They are not Radia data.

![Candidate airstrip sites near Limon, Colorado](examples/windrunner_candidates.png)

*Example output with default settings: the area around Limon, Colorado. Cyan lines are the 15 candidate
runways, numbered by flatness (#1 is flattest); black dots are wind turbines; light orange is anywhere a strip fits.
The ground check flags 4 of the 15 (ranks 3, 6, 10 and 13) as rougher than a typical real runway.*

## How it fits together

![How the pieces fit together: public data and requirements feed the screen; its sites are checked against
the real world; an LLM layer reads every result through one data layer; decisions go to a change log](docs/architecture.svg)

## Files

| File | What it does |
|---|---|
| `windrunner_strip_finder.py` | The GIS analysis. Elevation + land cover (Planetary Computer), turbines (USGS CSV), slope screen, sliding runway search, Part 77-style approach check (turbines, power lines, FAA-listed towers), top distinct sites. |
| `site_report.py` | The LLM writes an engineer-facing report from the results table. A number check flags any number in the report that isn't in the data. |
| `group_claims.py` | Checks what the LLM says about the sites: a count that doesn't match ("six sites", then three ranks), a claim about every site that isn't true ("all sites passed the dry check"), and the wrong verdict for one site ("rank 7 is rough" when it's flat). Used by the site report, the Ask agent, the feedback loop and the evals. |
| `agent_tuner.py` | An agent proposes settings, the harness runs the real analysis, the agent reads the results and iterates, then picks the best trial. Guardrails keep every setting within what the requirements allow (read from the system model), every trial is logged, and the digital thread checks the final pick against every requirement. |
| `requirements.json` | Stands in for a requirements-tool export (e.g. Jama): 13 siting requirements, a few written badly on purpose. |
| `windrunner_ground_ops.sysml` | Stands in for the system model (e.g. Genesys): a simplified SysML v2-style model with parts, requirement constraints and satisfy links. One threshold deliberately disagrees with the requirement text, and two requirements aren't modeled yet. |
| `digital_thread.py` | Ties it together: requirement quality checks, model-vs-text checks, screen settings derived from the model, verification of every site, test-case generation, and a traceability matrix. |
| `surrogate_model.py` | Machine learning on simulation data: runs the screen ~150 times across a Latin-hypercube design, trains and cross-validates a model that predicts the site count from the settings, ranks which settings matter, and checks a strip-length trade study against the real screen. |
| `ground_check.py` | A second opinion on every site the screen picks: re-measures the ground under it with USGS bare-earth elevation (10 m) and flags it "rough" if it's rougher than a typical real runway. It flags; it never deletes. |
| `soil_map.py` | The soil layer the screen searches with: which 30 m squares flood, from USDA's national soil map. A runway fits only if at most 5% of it is on soil that floods (REQ-012). |
| `obstacles.py` | Obstacles besides turbines for the approach check: power lines from OpenStreetMap and every tower, mast and stack in the FAA's Digital Obstacle File (REQ-013). |
| `soil.py` | A second look at every site, from USDA's live soil survey: the main soil under the strip, a "wet" flag if more than 5% of it floods or ponds, a "weak" flag if more than 5% is rated very limited for unpaved roads, and the engineering (AASHTO) class 50 cm down: sand and gravel make a good base, silt fair, clay poor. Satellite land cover can't see any of these. |
| `roads.py` | A third look at every site: does a road mapped on OpenStreetMap cross the strip? Satellite land cover misses most gravel roads. |
| `land.py` | Who manages the land under each strip, from USGS's PAD-US: state, federal, tribal... or private if it isn't listed. |
| `airspace.py` | Is the strip within 8 km of an airport, or under airspace that reaches the ground? From the FAA's public airspace data. |
| `water.py` | Is the strip in FEMA's 1%-a-year flood zone, or on a wetland mapped by Fish and Wildlife? Either means a permit. |
| `map_service.py` | Asks a public map service what lies under a strip, with a cache. The land, airspace and water checks share it. |
| `photo_check.py` | Experimental, not part of the pipeline: an image model reads close-up aerial photos of each strip for roads, fences, gullies and buildings. Its score is below. |
| `place.py` | Where the screen looks: Limon by default, or any town or coordinates in the lower 48 states. Works out the area, the map projection and a folder for that place's results. |
| `scan_state.py` | Runs the screen over every wind farm in one or more states and ranks all the sites in one list. |
| `validate.py` | Checks the screen against the real world. Check 1: does it accept 35 real runways on the Colorado plains (OurAirports), and 65 held-out ones in Kansas and Nebraska? Check 2: are its picks as flat as those runways, measured with bare-earth data? Both run before and after the flatness fix it led to. `validation_report.py` writes the report. |
| `project_data.py` | The data layer: one place to read every source (requirements, model, sites, validation, the agent's trials, the surrogate's runs), each with the file it came from and when that file was last written. |
| `ask_project.py` | Ask the project a question in plain English. An agent answers by calling tools built on the data layer (or by running the real screen for a what-if), so the code computes every fact. The harness refuses unknown tools, limits the steps, checks every number in the answer against the tool results, and lists the sources it used. |
| `feedback_loop.py` | Turns reviewer feedback into tests and lessons. A flagged sentence is saved with its data and re-checked on every test run; if no check catches it, the LLM proposes one general lesson, which reaches the report writer only after an engineer approves it (`lessons.json`). |
| `aerial.py` | The check a person does by eye: the USDA NAIP aerial photo of a site with the runway drawn on, to spot fences, roads, buildings and gullies the maps can't see. Shown in the app. |
| `app.py` | The demo app (Streamlit): the screen with live sliders and requirements check, the ask agent, the review loop, and the validation scores, on one page. |
| `wind.py` | Five years of hourly winds at the nearest airport (Iowa Environmental Mesonet): each site's share of hours with a crosswind of 20 knots or less for its heading. That's how REQ-010 is verified. |
| `change_log.py` | The change log (`change_log.jsonl`): every decision that changed how the project behaves (lessons approved or rejected, rule changes, eval results), with when, who and why. Shown in the app's Review tab. |
| `eval_report.py` | Scores the LLM-written report over several runs with the project's own checks (wrong comparisons, unverified numbers, fallbacks, failures, time), so a change such as an approved lesson or a different model shows its effect in numbers. |
| `claims.py` | Claims first (`python site_report.py --claims`): the model states its comparisons as JSON, the code checks each one exactly, and the report is written from the true ones only. Checking data instead of reading prose needs no patterns for new phrasings. |
| `eval_agent.py` | Scores the ask agent on questions whose answers the code works out from the data. |
| `llm.py` | Small helper for NVIDIA NIM (OpenAI-compatible API). |
| `run_all.py` | Runs every step below in order with one command, then prints a summary of what worked. |
| `build_report.py` | Gathers the latest output of every step into one file, `project_report.md`, with an at-a-glance summary at the top. Runs automatically as the last step of `run_all.py`. |

## Setup

```
pip install pystac-client planetary-computer odc-stac rioxarray numpy scipy matplotlib pyproj requests pandas openai python-dotenv scikit-learn streamlit
```

- Turbines: download the CSV zip from https://energy.usgs.gov/uswtdb/data/, unzip it, and put the `.csv` in this folder.
- LLM: get a free key at https://build.nvidia.com and put it in a `.env` file in this folder:
  `NVIDIA_API_KEY=nvapi-...` (or set it in your terminal, which takes priority over `.env`).

## The app

```
streamlit run app.py
```

Opens in the browser (usually http://localhost:8501). **Screen**: move the settings and the real screen
re-runs in about a second, with the map, the sites, the requirements check (drag the turbine clearance
below 1,000 m and REQ-005 turns red), and any site's aerial photo with the runway drawn on. **Ask**: ask the project a question; the agent answers from tools and
the checks run on its answer. **Review**: flag a wrong sentence in the site report, see whether a check
catches it, and approve or reject proposed lessons. **Validation**: the before/after scores. **Scans**: the
whole-state scans, on a map and in a table, filtered by state or by problem ("hide every site a road crosses"),
with every check of any one site. Run `run_all.py` once first; the Ask and Review tabs need the LLM key.

**Put it online (free):** on [Streamlit Community Cloud](https://share.streamlit.io), sign in with GitHub,
choose *Create app*, pick this repository, branch `main` and file `app.py`, and Python 3.13 under *Advanced
settings*. To turn on the Ask and Review tabs, add `NVIDIA_API_KEY = "nvapi-..."` under *Secrets*. Nothing else is
needed: without the turbine CSV, the app downloads Limon's turbines from the USGS, and the Scans tab shows the
eight-state sample. The first visit takes about 3 minutes while the maps download; after that it's quick.

## Run everything with one command

```
python run_all.py              # every step below, in order, then a summary table
python run_all.py --no-llm     # offline and fast: skips the LLM steps, digital thread runs rules-only
```

Everything ends up in one file, **`project_report.md`**: an at-a-glance table, then each step's results in
order. To rebuild it from whatever outputs exist, without rerunning anything: `python build_report.py`.

Also: `--skip-ml` (skip the surrogate model, whose first run is the slowest step), `--tests` (run the
tests at the end), `--dry-run` (show the plan only). Each step runs as its own program, so one failing
doesn't stop the rest, and an LLM step that gets stuck on a network problem is stopped after 10-20 minutes.
Without an API key, the LLM steps are skipped automatically.

## Scan a whole state

```
python scan_state.py CO               # Colorado: about 6 minutes the first time, about 1 minute after that
python scan_state.py CO KS TX IA OK IL MN WY --check 100 --per-state 20   # several states as one list
```

The eight-state run took about 3 hours the first time on top of an earlier Colorado-Kansas-Texas run (which
took 3 hours itself), and 35 minutes again once the maps were cached.

A site must be within 10 km of a wind turbine, so most of a state never needs downloading. The scan covers the turbines
with as few Limon-sized areas as it can (36 for Colorado's 3,320 turbines), runs the same screen on each, 4 at a time,
and merges the sites into one list. The flattest 40 (`--check 100` for more) also get every check: ground, soil,
roads, land, airspace, flood zone and wetlands. The flattest sites cluster in one state (Texas has 81 of the
flattest 100), so `--per-state 20` also checks the flattest 20 of every state. Then the checked sites are numbered
again by how hard their problems are to fix (`build_rank`, with the problems listed in `problems`), so the most
buildable site comes first, not just the flattest. Each problem has a rough cost (`COST` in `scan_state.py`): 1 for
a clay subgrade (a thicker gravel base), 2 for a road, wet soil, a flood zone or a nearby airport, and 3 for rough
ground or a wetland (earthwork, or a federal permit). A check with no data costs 1: a site nobody could check isn't
as ready as one that passed, but it isn't a known problem either. The costs are a judgment call, easy to change.

The free map servers sometimes refuse a check when they're busy. `--recheck` reuses the saved scan and runs
only the missing checks, without loading the maps again. `--photos 10` shows the 10 best sites' aerial photos
to an image model (set `PHOTO_MODEL_LOCAL=qwen2.5vl:7b` to use a free local one), which adds a problem when it
sees a road, a ditch or a building on the strip. It misses about half of what's there, so a "nothing seen" isn't
a pass and costs nothing.

![Airstrip sites near the wind farms of eight central states](examples/central_us_sites.png)

Colorado, Kansas, Texas, Iowa, Oklahoma, Illinois, Minnesota and Wyoming have 48,416 turbines, covered by 539
areas, and 4,677 sites. 221 were checked: the flattest 100 plus the flattest 20 of each state. One site passes
every check. The top 9, with the 10 best sites' photos searched for tracks (`--photos 10`):

| Build rank | Flatness rank | Where | The problems (cost) |
|---|---|---|---|
| 1 | 1201 | southern Wyoming, 65 km north of Laramie | none found (0) |
| 2 | 81 | the south Texas coastal plain | clay subgrade (1) |
| 3, 4, 5 | 833, 923, 1007 | southern Wyoming, 30–40 km west of 1 | clay subgrade (1) |
| 6 | 8 | south Texas, near the Rio Grande valley | clay subgrade, no FEMA map (2) |
| 7 | 45 | Red River Valley, Minnesota | wet soil (2) |
| 8, 9 | 56, 62 | the south Texas coastal plain | clay subgrade, a track across the strip on the photo (2) |

The best site is far down the flatness list: flat land is often flat because a river made it, and rivers bring
wet soil, flood zones and roads. Without the per-state picks it would never have been checked.

Claude also looked at the photos of 6 of these by eye (Dec 2026): the Wyoming sites 1 and 3 are open grazing
land with nothing across the strip. The farm sites are plowed fields, and 3 of them (numbers 7, 8 and 9) have a
dirt farm track across the strip that OpenStreetMap doesn't show. The photo search found 2 of those 3 (the
Minnesota track scored just under the line); the Qwen image model found none. Easy to move, but "no mapped
road" isn't "no road".

What held the others back:

- **Clay subgrade:** 190 of 221 (AASHTO A-6 or A-7 half a meter down). A real strip on clay needs a thicker
  gravel base. Only Colorado, Wyoming and Minnesota have many silty ("fair") sites.
- **Roads:** 165 of 221 have a mapped road across the strip.
- **No FEMA map:** 93 of 221. Many rural counties have never been mapped, so this means "unknown", not "safe".
- **Near an airport:** 77 of 221, mostly small private fields (ranch strips, crop dusters). That's a problem for
  sharing the sky, but it also means flying already happens there.
- **Wet soil:** 48. **Flood zone:** 35. **Wetlands:** 69. **Land:** 201 private; the rest state, federal or tribal.
- **By state:** the typical checked site has 3 problems in every state but Illinois, Kansas and Minnesota (3.5–4).

The full list: [`central_us_sites.csv`](examples/central_us_sites.csv).

## Run, in order

1. `python windrunner_strip_finder.py`
   Downloads data once (cached in `layers_cache.npz`), writes `windrunner_candidates.png`, `windrunner_candidates.csv`, `run_settings.json`.
   Then `python ground_check.py` adds a bare-earth "flat / rough" check of each site to the CSV.
   Then `python soil.py` adds a "dry / wet" check from the USDA soil survey.
   Then `python roads.py` adds a "road crosses" check from OpenStreetMap, and `python land.py` says who manages the land.
   Then `python airspace.py` looks for nearby airports and airspace, and `python water.py` for flood zones and wetlands.
   **Another place:** `python run_all.py --place "Sweetwater, TX"` (or `"32.47,-100.41"`) screens a Limon-sized area around
   any place in the lower 48 states, with the nearest airport's winds, and saves to `places/`. The site report, digital thread,
   Ask agent and app work there too; the agent tuner and surrogate model run for Limon only. The app's sidebar picks the place.
   Town names are looked up with OpenStreetMap.
2. Optional: write `site_notes.txt` with what you saw on satellite imagery, one line per site, e.g. `2: close to I-70`.
3. `python site_report.py` writes `site_report.md`.
4. `python agent_tuner.py` writes `agent_summary.md`, `agent_trace.json`, `agent_best_sites.png`, `agent_best_sites.csv`.
   Custom goal: `python agent_tuner.py --rounds 8 --goal "Find at least 8 sites within 5 km of a turbine."`
5. `python digital_thread.py` (or `--no-llm` for rules only) writes `thread_report.md`, `traceability.csv`,
   `test_cases.json`, `thread_sites.png`, `thread_sites.csv`.
6. `python surrogate_model.py` runs the screen ~150 times (about 10 minutes, saved to `surrogate_runs.csv` so
   it only happens once), then writes `surrogate_report.md` and `surrogate_trends.png`. No LLM involved.
7. `python validate.py` checks the screen against real runways and bare-earth heights (downloads are cached in
   `validation_cache/`), then writes `validation_report.md`, `validation_runways.csv`, `validation_picks.csv`.

Ask and review (both use the LLM):

- `python ask_project.py "Which rough sites are within 2 km of a turbine?"`
- `python feedback_loop.py add "<sentence>" "<why it's wrong>"`, then `python feedback_loop.py review`, then
  `python feedback_loop.py approve L1` (or `reject L1`). `feedback_report.md` shows what was caught and learned.

## Example outputs

Fixed copies from one run with default settings (December 2026), in `examples/`. LLM output varies from run to run.

- [`project_report.md`](examples/project_report.md): **start here.** Everything below in one file, with an
  at-a-glance table, all three maps and charts, and the caveats.
- [`site_report.md`](examples/site_report.md): the LLM-written site report, with its two checks at the bottom.
  An earlier report passed the number check but made three wrong comparisons (it called 1,696 m "lower" than
  1,649 m, for one). Now the code works out every ranking and hands it to the LLM, and a comparison check
  flags wrong ranges, "most/least", "higher/lower", counts and flat/rough/dry/wet claims; those old reports are
  kept as test cases in `tests/fixtures/`. The report is written one section at a time, so a section that
  needs a lot of thinking can't sink the whole report. Vague claims with no number to test still get through
  (an earlier report called rank 1's turbine at 2,970 m "relatively distant", when it was the closest of the
  top 5), so an engineer still reads the text, and `feedback_loop.py` turns what they catch into tests.
- [`agent_summary.md`](examples/agent_summary.md): the agent's allowed ranges and the requirement behind each,
  every trial it ran with its reasoning, its pick, and the digital thread's requirements check of that pick.
- [`thread_report.md`](examples/thread_report.md): the digital thread report: requirement quality, model-vs-text
  checks, verification, test cases, and the traceability matrix.
- [`validation_report.md`](examples/validation_report.md): the screen against 35 real runways and against
  bare-earth heights, before and after the flatness fix, with the reason for every rejection.
- [`surrogate_report.md`](examples/surrogate_report.md): the surrogate model: how well it predicts runs it never
  saw, which settings matter most, the trend of each setting, and a strip-length trade study checked against
  the real screen.

## Validation against real runways

A screen can be tested against itself forever and still be wrong about the world, so `validate.py` asks
two questions with outside data:

1. **Is it too strict?** 35 real runways on the eastern Colorado plains (from OurAirports) are places someone
   already judged flat enough. The screen's own rules should accept them.
2. **Is it too loose?** Each site the screen picks is measured again with USGS 3DEP bare-earth elevation and
   compared with how flat those real runways are.

The first run found a real problem: the screen rejected **31 of the 35 real runways**, Limon's own airport
included. It required *every* 30 m square under a runway to be under 1.5%, and the elevation data has small
errors (about 0.25 m), so almost every long runway had at least one square that looked too steep. The fix:
smooth the heights over 90 m before measuring slope, and allow 5% of the squares to be rough (never water or
buildings). That fix is now a requirement in the model (REQ-011), and REQ-002 says how slope is measured.

| | Before the fix | After |
|---|---|---|
| Real runways accepted (terrain only) | 4/35 | 22/35 |
| Held-out runways accepted (terrain only) | 14/65 | 45/65 |
| Iowa runways accepted (terrain only) | 5/40 | 18/40 |
| West Texas runways accepted (terrain only) | 9/39 | 20/39 |
| **All four regions: only runways that meet the rule on bare-earth data** | **24/45** | **44/45** |
| Sites picked near Limon | 4 | 15 |
| Picks as flat as a typical real runway | 4/4 | 11/15 |

**Does the rule work outside the plains?** The last row answers that. Iowa and Texas accept fewer real runways,
but mostly because those runways are steeper than the WindRunner's limit: small airports may go up to 2%. Counting
only the runways that meet the limit on accurate bare-earth data, the screen accepts 44 of 45. So the rule stays the
same everywhere. `run_all.py --place` repeats this test on the 40 real runways nearest to the place. One caution: only
3 of Iowa's 40 runways meet the limit, so Iowa's own score rests on 3.

A third check is done by eye: `aerial.py` shows each site's aerial photo with the runway drawn on. Rank 1's
photo shows the strip crossing three field boundaries (likely fences) that no map shows; rank 8's, which the
ground check flags as rough, shows eroded gullies beside it and a dirt road across its north end.

The fix triples the good sites, but lets a few rough ones through: roughness about 10 m across that the
screen's 30 m data can't see. That's why `ground_check.py` now re-measures every pick and flags the rough
ones, rather than trusting the screen.

The fix was chosen on the same 35 runways it's scored on, so check 1 is repeated on a **held-out set**: all
65 runways in western Kansas and Nebraska, which played no part in choosing it. It accepts 69% of them
(63% in Colorado), so the fix wasn't just fitted to Colorado. Two cautions: that ground is a little flatter
(its typical runway is 0.91% against 1.02%), and most of the 20 it still rejects really are steeper (median
1.48% bare earth, against 0.79% for the ones it accepts). Small airports may be built up to 2%; the
WindRunner screen asks for 1.5%.

## Soil: searching for dry ground

Flat, open land is often flat because it's a river bottom. The screen used to check soil only afterwards, so it kept
choosing wet ground. Now flood-prone soil is part of the search (`soil_map.py`), and USDA's live survey
checks every pick again (`soil.py`):

| Sites that are both flat and dry | Soil checked afterwards | Soil in the search |
|---|---|---|
| Limon, Colorado | 7 of 15 | 10 of 15 (2 more are flat but partly unsurveyed) |
| Sweetwater, Texas | not compared | 14 of 15 |
| Western Iowa (41.60, -94.90) | 0 of 7 | no sites: all the flat ground is river bottom |

The 5% limit is now a requirement (REQ-012): the system model sets it, and the digital thread measures it on every
site. If the soil map can't be downloaded, REQ-012 shows NO DATA instead of a pass.

The second check still matters. The search's map can't say how often ground ponds, and one Sweetwater site turned
out to be 27% on clay that does. Neither measures how much weight the ground can carry, but USDA rates each soil
for unpaved roads (low strength, shrink-swell, frost heave), and `soil.py` flags a strip as "weak" when more than
5% of it is "very limited". That rating is written for cars and trucks, so it's a first screen, not a bearing test.

## Roads and aerial photos

The screen's land cover is satellite data at 30 m, so a 6 m gravel road across a strip usually vanishes. Claude
(the AI that helped write this project) labelled close-up aerial photos of all 15 Limon sites by eye (45
photos, 3 per strip, in `photo_labels.json`), and those labels scored two ways of finding what's on the ground:

| | Roads found | False alarms | Gullies found | Buildings found |
|---|---|---|---|---|
| OpenStreetMap (`roads.py`) | 8 of 12 | 1 of 24 | not mapped | not checked |
| Image model, Qwen2.5-VL 7B on a laptop (`photo_check.py`) | 6 of 12 | 0 | 0 of 5 | 1 of 2 |
| Line search, no model (`photo_check.line_check`) | 11 of 12 | 4 of 24 | not separated | not checked |

The line search looks for a narrow band, lighter or darker than the ground on both sides, running all the way
across the strip at any angle up to 60 degrees. Most of its false alarms are field edges, which often carry a
fence, so they're worth a look anyway. Its one threshold was picked on these same 45 photos, so the score is
optimistic; on the 6 scan sites above it found 2 of 3 tracks with no false alarm. `scan_state.py --photos` uses it.

The photos are of the 15 sites on the list before power lines were checked (one had a highway across it).
`roads.py` is now part of the pipeline: on the current list, 11 of the 15 Limon sites have a mapped road across
them, mostly gravel county roads and farm tracks. It misses unmapped tracks, so "no mapped road" isn't "no road".

The image model is right when it says yes, but it misses too much to trust a "nothing seen": it called a strip
crossed by a creek and a road junction clean. So it stays out of the pipeline. To try another model:

```
ollama pull qwen2.5vl:7b
PHOTO_MODEL_LOCAL=qwen2.5vl:7b python photo_check.py --score     # free, runs on this computer
python photo_check.py --score                                     # NVIDIA's 120B model, with the API key
```

Each model's answers are cached and scored separately. The labels were made before any model answered, but
a person should check them before anyone relies on the score.

## Power lines, soil strength and land

Three more things the screen used to ignore:

- **Power lines and towers in the approach (REQ-013).** The approach check now counts power lines mapped on
  OpenStreetMap (about 28,000 points every 30 m around Limon, most with an assumed height of 35 m) and the 61
  towers and masts the FAA lists nearby, as well as turbines. It skipped 98 blocked spots instead of 66, and 6 of
  the old 15 sites changed: three had a transmission line in the approach, one an FAA-listed obstacle, and two
  lost their place to new sites within 5 km of them.
- **Soil strength.** 13 of the 15 strips are "firm"; rank 3 (6% weak) and rank 15 (91%, almost all on soil USDA
  rates very limited for unpaved roads) are "weak". A second measure looks 50 cm down, below the topsoil, at the
  soil's engineering class (AASHTO): 14 of the 15 are on clay there (A-6 or A-7), a "poor" base that softens
  and swells when wet; only rank 2 is on silt ("fair"). That's the clay layer these plains soils have under the
  topsoil, and it means any strip here needs a thick gravel base. How thick depends on the aircraft's wheel
  loads, which this project doesn't have.
- **Who manages the land.** 13 are private; ranks 6 and 8 are on Colorado State Land Board trust land, which
  means one landlord to ask instead of several farmers.

The app's check button and the whole-state scan run all of these too.

## Airspace, flood zones and wetlands

Three things that need someone's permission, each from a free public map service:

- **Airspace.** Ranks 4 and 15 are within 8 km of Limon's own airport (LIC), so they'd share its traffic pattern.
  No site is under airspace that reaches the ground. The check skips the Class E airspace that starts 700 or
  1,200 ft up, because almost every place in the US has it.
- **Flood zones.** Ranks 4 and 14 touch FEMA's zone A (the 1%-a-year flood area, not studied in detail). The
  soil check rated both "dry": FEMA's line and USDA's soil survey don't always agree, and FEMA's line is the one a
  county permit goes by.
- **Wetlands.** 5 of the 15 touch a mapped wetland, mostly a creek channel ("Riverine") or a wet meadow. Filling
  one needs a federal permit, so a person should look at the photo before counting a site out.

None of these is a requirement in the digital thread, because each is a "go ask" flag, not a pass or fail.

## Wind and earthwork

- **Wind (REQ-010).** Five years of hourly winds at Limon's airport give each site's wind coverage: the share of
  hours with a crosswind of 20 knots or less on its heading. All 15 sites are covered 97.1-99.8% of the time,
  so REQ-010 (95%) passes. It used to be a gap in the traceability matrix, because its text said "within aircraft
  limits", which nobody could check. The 20 knots is an assumption (the FAA design value for the largest
  aircraft; the WindRunner's own limit isn't public), and it matters: at 16 knots, east-west runways drop to
  about 93% and would fail.
- **Earthwork.** The ground check estimates the earth to cut and fill to grade each strip, from bare-earth
  heights. The 3 rough sites need the most (156,400-249,300 m3), the flat ones 31,500-93,800 m3: a cost
  figure that ranks sites differently from slope alone.

## Evals: measuring the LLM, not trusting one run

`eval_report.py` writes the site report several times and scores every run with the project's own checks;
`eval_agent.py` asks the agent questions whose answers the code works out. Results go to `eval_results.json`
and the change log. What the first experiment taught:

- **Did the approved lessons help?** No measurable effect: 0.45 wrong comparisons per report without them
  (11 reports), 0.83 with them (6). The spread between runs (about 1.1 per report) is bigger than that gap;
  telling a change of one mistake per report apart would take about 19 runs per condition.
- **Is a bigger model better?** Nemotron Ultra (550B) scored 1.0 (4 reports): no clear difference, but it was
  faster. It first scored 3.5, and nearly all of that was the checker misreading its richer wording.
- **The measuring tool needed fixing first, twice.** The lessons made the model write scoped claims ("within
  the top five, rank 3 has the highest elevation"), and the bigger model wrote ordinals ("the second-smallest
  grade") with typographic hyphens and spaces ("9 648 m"). The checks judged those wrongly, so they were taught
  scopes, ordinals and typography, and every eval was re-scored on its saved reports with the final checks.
  Comparisons run on a frozen data snapshot, so only the change being tested differs.
- **Does writing claims first help?** (`claims.py`, 8 reports each, same day, same data.) Not measurably:
  0.25 wrong comparisons per report with claims first, 0.12 without, and it took 70% longer (about 200 s
  against 115 s). But it showed *where* the mistakes happen: stated as data, 192 of 194 claims were true,
  and the code caught the other 2 before writing. The mistakes come later, in the prose, where the model
  says things that aren't on its own checked list. So the next step is prose that cites its claims, not
  better claims. It stays off by default (`--claims`).
- **The lessons, again, with more runs:** 0.43 per report with L1+L2 (14 reports over two days), against 0.45
  without (11). No effect. The same setup scored 0.83 one afternoon and 0.12 the next, which is why one eval
  of 6 runs proves little.

## Tests

```
python -m unittest discover tests -v
```

Offline tests with a fake LLM, and made-up data with known answers for the surrogate model, so no key or
network is needed. A few tests are skipped unless the data files, the download cache, or a `.env` key are present.

## What the digital thread does

```
requirements.json ──► quality checks (vague words, no "shall", compound, not measurable)
        │
        ▼
windrunner_ground_ops.sysml ──► model-vs-text check (does each threshold match the requirement?)
        │
        ▼  constraints become settings: length, slope, turbine distances, flood-prone soil
windrunner_strip_finder.py ──► candidate sites
        │
        ▼
verification (every site vs. every modeled requirement) ──► test cases ──► traceability matrix
```

Things to try:

- Change `strip.lengthM >= 1830` in the `.sysml` file to `3500` and rerun. The screen follows the model, so
  fewer sites qualify (15 drop to 10 in the default area; up to 3,000 m the screen still finds its maximum of
  15), and the checker flags that the model no longer matches the requirement text.
- Change REQ-002's `<= 1.5` to `<= 1.0` and rerun: the screen finds 10 sites instead of 15, and the agent's
  slope range shrinks to 0.8-1.0%, because both read the same model.
- Fix REQ-003 (the model says 1.2%, the text says 1.0%) and watch it move from INCONSISTENT to OK.
- Change REQ-005's `>= 1000` to `>= 2000` and rerun `agent_tuner.py`. The agent reads its allowed ranges
  from the same model, so its turbine-clearance range now starts at 2,000 m.

The agent's ranges come from the model because hand-typed ones drifted. An earlier version allowed a
500 m turbine clearance, and the agent picked a trial where 4 of its 6 sites were 516-845 m from a turbine,
breaking REQ-005's 1,000 m. Its guardrails were obeyed; they were just wrong. Now the agent can't go below a
requirement, and `digital_thread.check_run()` checks its pick against every modeled requirement.

What's simplified: the `.sysml` file is SysML v2-style text read with a small parser, not a model exported from a
SysML tool, and the requirements are a JSON file rather than a live Jama connection. A real thread would read both
through their APIs and also link to PLM (part and configuration data) and to simulation results.

## Design principle

The code computes every number. The LLM only decides what to try next, drafts tests and rewrites, and
explains the trade-offs, and the harness checks its work: settings are clamped to the ranges the requirements allow, repeated or
malformed proposals are rejected, report numbers and comparisons are verified against the data, and drafted tests that cite
unknown requirements or leave out a threshold are rejected. LLM rewrites are suggestions for an engineer to approve.
The surrogate model follows the same rule: it only predicts, it's scored on runs it never saw, and its
trade-study answers are checked against the real screen. And so does the screen itself: `validate.py` tests
it against real runways, and `ground_check.py` re-measures every pick with better data instead of trusting it.
