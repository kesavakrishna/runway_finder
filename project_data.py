"""
The project's data layer: one place to read everything the project knows, and where each piece came from.

WHY
  Each script writes its own files: the screen writes the sites, the digital thread writes the
  traceability matrix, validate.py writes the validation results, and so on. Anything that wants to
  answer a question across them (the "ask the project" agent, the app) would otherwise need to know
  every file name and format. This module is the single door: ask for a source by name, get the
  data back with its file and the time that file was last written, so a stale answer is visible.

  At Radia's scale the same idea would sit over Jama (requirements), a SysML tool, GIS layers,
  simulation results and PLM. The hard parts are the same as here, just bigger: shared names
  across tools (digital_thread.ATTRIBUTE_MAP), knowing how fresh each number is, and having code,
  not the LLM, compute the answers.

Use:
  import project_data as pdata
  pdata.load("sites")          # a DataFrame
  pdata.source("sites")        # {"file": ..., "about": ..., "updated": "2026-11-28 14:03"}
  pdata.catalog()              # every source, with whether it exists and when it was updated
"""

import json
import os
from datetime import datetime

import pandas as pd

import place

HERE = os.path.dirname(os.path.abspath(__file__))

# Every source: (file, what it is, the command that makes it).
SOURCES = {
    "sites": ("windrunner_candidates.csv", "the screen's ranked sites, with the ground, soil, road, land, airspace and water checks",
              "python windrunner_strip_finder.py && python ground_check.py && python soil.py && python roads.py "
              "&& python land.py && python airspace.py && python water.py"),
    "run_settings": ("run_settings.json", "the settings and summary numbers of that screen run",
                     "python windrunner_strip_finder.py"),
    "requirements": ("requirements.json", "the requirement texts (stands in for a tool such as Jama)",
                     "(an input file)"),
    "model": ("windrunner_ground_ops.sysml", "the system model (stands in for a SysML tool)",
              "(an input file)"),
    "traceability": ("traceability.csv", "the digital thread's matrix: requirement -> model -> result",
                     "python digital_thread.py"),
    "validation_runways": ("validation_runways.csv", "real runways checked with the screen's rules",
                           "python validate.py"),
    "validation_heldout": ("validation_heldout.csv", "held-out real runways (Kansas, Nebraska) the "
                           "flatness fix was never tuned on", "python validate.py"),
    "validation_picks": ("validation_picks.csv", "the screen's picks re-measured with bare-earth heights",
                         "python validate.py"),
    "agent_trace": ("agent_trace.json", "every trial the tuning agent ran, and its pick",
                    "python agent_tuner.py"),
    "surrogate_runs": ("surrogate_runs.csv", "the screen runs the surrogate model was trained on",
                       "python surrogate_model.py"),
    "site_report": ("site_report.md", "the LLM-written site report, with its number and comparison checks",
                    "python site_report.py"),
    "validation_report": ("validation_report.md", "the full validation report", "python validate.py"),
    "feedback": ("feedback.json", "sentences reviewers flagged, with the data each was written from",
                 'python feedback_loop.py add "<sentence>" "<why>"'),
    "lessons": ("lessons.json", "lessons proposed from feedback, and the engineer's decision on each",
                "python feedback_loop.py review"),
    "change_log": ("change_log.jsonl", "every decision that changed the project's behavior: when, who, why",
                   'python change_log.py "<what changed and why>"'),
}
# These belong to the whole project. Every other source belongs to one place (see place.py).
SHARED = ("requirements", "model", "feedback", "lessons", "change_log")
TIME_FORMAT = "%Y-%m-%d %H:%M"


def path(name):
    if name not in SOURCES:
        raise KeyError(f"unknown source {name!r}; known sources: {', '.join(SOURCES)}")
    folder = "" if name in SHARED else place.FOLDER
    return os.path.join(HERE, folder, SOURCES[name][0])


def source(name):
    """Where a source comes from and how fresh it is ('updated' is None if the file doesn't exist yet)."""
    file, about, command = SOURCES[name]
    p = path(name)
    updated = datetime.fromtimestamp(os.path.getmtime(p)).strftime(TIME_FORMAT) if os.path.exists(p) else None
    return {"name": name, "file": file, "about": about, "made_by": command, "updated": updated}


def catalog():
    """Every source the project has, for showing a person (or an agent) what can be asked about."""
    return [source(name) for name in SOURCES]


def load(name):
    """
    The contents of one source: a DataFrame for .csv, a dict for .json, a list for .jsonl, else text.
    A missing file raises FileNotFoundError naming the command that makes it.
    """
    p = path(name)
    if not os.path.exists(p):
        command = SOURCES[name][2]
        if place.CENTER and name not in SHARED:
            command = f'python run_all.py --place "{place.CENTER[0]},{place.CENTER[1]}"'
        raise FileNotFoundError(f"{SOURCES[name][0]} doesn't exist yet; run: {command}")
    if p.endswith(".csv"):
        return pd.read_csv(p)
    with open(p, encoding="utf-8") as f:
        if p.endswith(".jsonl"):                     # one JSON object per line -> a list
            return [json.loads(line) for line in f if line.strip()]
        return json.load(f) if p.endswith(".json") else f.read()
