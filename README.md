# WindRunner airstrip screen

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near a wind farm,
plus an LLM layer that explains the results, an agent that tunes the screen toward a goal, a small
digital thread that connects requirements and a system model to the screen, and a machine-learning
surrogate model trained on the screen's own runs.

The requirements and system model are illustrative, written for this demo. They are not Radia data.

![Candidate airstrip sites near Limon, Colorado](examples/windrunner_candidates.png)

*Example output with default settings: the area around Limon, Colorado. Cyan lines are the 4 candidate
runways, numbered by flatness (#1 is flattest); black dots are wind turbines; light orange is anywhere a strip fits.*

## Files

| File | What it does |
|---|---|
| `windrunner_strip_finder.py` | The GIS analysis. Elevation + land cover (Planetary Computer), turbines (USGS CSV), slope screen, sliding runway search, Part 77-style approach check, top distinct sites. |
| `site_report.py` | The LLM writes an engineer-facing report from the results table. A number check flags any number in the report that isn't in the data. |
| `agent_tuner.py` | An agent proposes settings, the harness runs the real analysis, the agent reads the results and iterates, then picks the best trial. Guardrails keep every setting within what the requirements allow (read from the system model), every trial is logged, and the digital thread checks the final pick against every requirement. |
| `requirements.json` | Stands in for a requirements-tool export (e.g. Jama): 10 siting requirements, a few written badly on purpose. |
| `windrunner_ground_ops.sysml` | Stands in for the system model (e.g. Genesys): a simplified SysML v2-style model with parts, requirement constraints and satisfy links. One threshold deliberately disagrees with the requirement text, and three requirements aren't modeled yet. |
| `digital_thread.py` | Ties it together: requirement quality checks, model-vs-text checks, screen settings derived from the model, verification of every site, test-case generation, and a traceability matrix. |
| `surrogate_model.py` | Machine learning on simulation data: runs the screen ~150 times across a Latin-hypercube design, trains and cross-validates a model that predicts the site count from the settings, ranks which settings matter, and checks a strip-length trade study against the real screen. |
| `llm.py` | Small helper for NVIDIA NIM (OpenAI-compatible API). |
| `run_all.py` | Runs every step below in order with one command, then prints a summary of what worked. |
| `build_report.py` | Gathers the latest output of every step into one file, `project_report.md`, with an at-a-glance summary at the top. Runs automatically as the last step of `run_all.py`. |

## Setup

```
pip install pystac-client planetary-computer odc-stac rioxarray numpy scipy matplotlib pyproj requests pandas openai python-dotenv scikit-learn
```

- Turbines: download the CSV zip from https://energy.usgs.gov/uswtdb/data/, unzip it, and put the `.csv` in this folder.
- LLM: get a free key at https://build.nvidia.com and put it in a `.env` file in this folder:
  `NVIDIA_API_KEY=nvapi-...` (or set it in your terminal, which takes priority over `.env`).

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

## Run, in order

1. `python windrunner_strip_finder.py`
   Downloads data once (cached in `layers_cache.npz`), writes `windrunner_candidates.png`, `windrunner_candidates.csv`, `run_settings.json`.
2. Optional: write `site_notes.txt` with what you saw on satellite imagery, one line per site, e.g. `2: close to I-70`.
3. `python site_report.py` writes `site_report.md`.
4. `python agent_tuner.py` writes `agent_summary.md`, `agent_trace.json`, `agent_best_sites.png`, `agent_best_sites.csv`.
   Custom goal: `python agent_tuner.py --rounds 8 --goal "Find at least 8 sites within 5 km of a turbine."`
5. `python digital_thread.py` (or `--no-llm` for rules only) writes `thread_report.md`, `traceability.csv`,
   `test_cases.json`, `thread_sites.png`, `thread_sites.csv`.
6. `python surrogate_model.py` runs the screen ~150 times (about 10 minutes, saved to `surrogate_runs.csv` so
   it only happens once), then writes `surrogate_report.md` and `surrogate_trends.png`. No LLM involved.

## Example outputs

Fixed copies from one run with default settings, in `examples/`. LLM output varies from run to run.

- [`project_report.md`](examples/project_report.md): **start here.** Everything below in one file, with an
  at-a-glance table, all three maps and charts, and the caveats.
- [`site_report.md`](examples/site_report.md): the LLM-written site report. The number check passed, but two
  sentences are wrong: it calls the 5,000 m spacing **between sites** a "minimum turbine separation threshold"
  met only by Site 2, and it calls Site 3's 2,881 m turbine "second-closest" (it's the closest). The check
  confirms every number exists in the data, not that each sentence uses it correctly, so an engineer still
  reviews the text.
- [`agent_summary.md`](examples/agent_summary.md): the agent's allowed ranges and the requirement behind each,
  every trial it ran with its reasoning, its pick, and the digital thread's requirements check of that pick.
- [`thread_report.md`](examples/thread_report.md): the digital thread report: requirement quality, model-vs-text
  checks, verification, test cases, and the traceability matrix.
- [`surrogate_report.md`](examples/surrogate_report.md): the surrogate model: how well it predicts runs it never
  saw, which settings matter most, the trend of each setting, and a strip-length trade study checked against
  the real screen.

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
        ▼  constraints become settings: length, slope, turbine distances
windrunner_strip_finder.py ──► candidate sites
        │
        ▼
verification (every site vs. every modeled requirement) ──► test cases ──► traceability matrix
```

Things to try:

- Change `strip.lengthM >= 1830` in the `.sysml` file to `2400` and rerun. The screen follows the model, so
  fewer sites qualify (4 drop to 1 in the default area), and the checker flags that the model no longer
  matches the requirement text. At 3000 no site in the default area qualifies.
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
malformed proposals are rejected, report numbers are verified against the data, and drafted tests that cite
unknown requirements or leave out a threshold are rejected. LLM rewrites are suggestions for an engineer to approve.
The surrogate model follows the same rule: it only predicts, it's scored on runs it never saw, and its
trade-study answers are checked against the real screen.
