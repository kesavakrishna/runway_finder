# WindRunner airstrip screen

A first-pass screen for where a 1,830 m (6,000 ft) semi-prepared airstrip could fit near a wind farm,
plus an LLM layer that explains the results and an agent that tunes the screen toward a goal.

![Candidate airstrip sites near Limon, Colorado](examples/windrunner_candidates.png)

*Example output with default settings: the area around Limon, Colorado. Cyan lines are the 4 candidate
runways, numbered by flatness (#1 is flattest); black dots are wind turbines; light orange is anywhere a strip fits.*

## Files

| File | What it does |
|---|---|
| `windrunner_strip_finder.py` | The GIS analysis. Elevation + land cover (Planetary Computer), turbines (USGS CSV), slope screen, sliding runway search, Part 77-style approach check, top distinct sites. |
| `site_report.py` | Step 5. The LLM writes an engineer-facing report from the results table. A number check flags any number in the report that isn't in the data. |
| `agent_tuner.py` | Step 6. An agent proposes settings, the harness runs the real analysis, the agent reads the results and iterates, then picks the best trial. Guardrails keep settings in range; every trial is logged. |
| `llm.py` | Small helper for NVIDIA NIM (OpenAI-compatible API). |

## Setup

```
pip install pystac-client planetary-computer odc-stac rioxarray numpy scipy matplotlib pyproj requests pandas openai python-dotenv
```

- Turbines: download the CSV zip from https://energy.usgs.gov/uswtdb/data/, unzip it, and put the `.csv` in this folder.
- LLM: get a free key at https://build.nvidia.com and put it in a `.env` file in this folder:
  `NVIDIA_API_KEY=nvapi-...` (or set it in your terminal, which takes priority over `.env`).

## Run, in order

1. `python windrunner_strip_finder.py`
   Downloads data once (cached in `layers_cache.npz`), writes `windrunner_candidates.png`, `windrunner_candidates.csv`, `run_settings.json`.
2. Optional: write `site_notes.txt` with what you saw on satellite imagery, one line per site, e.g. `2: close to I-70`.
3. `python site_report.py` writes `site_report.md`.
4. `python agent_tuner.py` writes `agent_summary.md`, `agent_trace.json`, `agent_best_sites.png`, `agent_best_sites.csv`.
   Custom goal: `python agent_tuner.py --rounds 8 --goal "Find at least 8 sites within 5 km of a turbine."`

## Design principle

The code computes every number. The LLM only decides what to try next and explains the trade-offs,
and the harness checks its work: settings are clamped to safe ranges, repeated or malformed
proposals are rejected, and report numbers are verified against the data.
