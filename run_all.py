"""
Run the whole project with one command, in the README's order:

  1. GIS screen          windrunner_strip_finder.py   ~10 s
  2. Ground check        ground_check.py              ~1 min the first time (downloads), ~1 s after
  2b. Soil check         soil.py                      ~30 s the first time (downloads), ~5 s after
  2c. Road check         roads.py                     ~1 min the first time (downloads), ~2 s after
  2d. Land check         land.py                      ~10 s the first time (downloads), ~1 s after
  2e. Airspace check     airspace.py                  ~10 s the first time (downloads), ~1 s after
  2f. Water check        water.py                     ~10 s the first time (downloads), ~1 s after
  3. Site report (LLM)   site_report.py               ~2-3 min
  4. Agent tuner (LLM)   agent_tuner.py               ~5-10 min
  5. Digital thread      digital_thread.py            ~10 s without the LLM, ~3-4 min with it
  6. Surrogate (ML)      surrogate_model.py           ~10 min the first time, under a minute after that
                                                      (its simulation runs are saved and reused)
  7. Validation          validate.py                  ~10 min the first time (downloads), ~1 min after
  8. Combined report     build_report.py              ~1 s: every step's results in one file
                                                      (project_report.md)

Each step runs as its own program, exactly as if you typed "python <script>" yourself, so one
step failing doesn't stop the rest. A summary table at the end shows what worked.

Run:
  python run_all.py                 # everything (the LLM steps need NVIDIA_API_KEY in .env)
  python run_all.py --no-llm        # skips steps 3-4, runs the digital thread rules-only
  python run_all.py --skip-ml       # skip the surrogate model (its first run is the slowest step)
  python run_all.py --tests         # also run the test suite at the end
  python run_all.py --dry-run       # show what would run, without running anything
  python run_all.py --place "Sweetwater, TX"    # another US place (or "32.47,-100.41")
If no API key is found, the LLM steps are skipped automatically, as with --no-llm.
"""

import argparse
import os
import subprocess
import sys
import time

import place

# The project folder; every script reads its inputs here.
HERE = os.path.dirname(os.path.abspath(__file__))
BANNER = "=" * 90      # the line printed above and below each step's heading

# The steps, in order. For each one:
#   args     what comes after "python" on the command line
#   llm      True = needs the LLM; "optional" = runs either way (with --no-llm when the LLM is off)
#   limit    minutes before the step is stopped (None = no limit). The LLM steps get limits because a
#            network drop can leave a call retrying for 25 minutes; the limits are generous compared
#            with how long the steps normally take, so they only trigger when something is stuck.
#   outputs  what the step writes, for the summary
STEPS = [
    {"name": "GIS screen", "args": ["windrunner_strip_finder.py"], "llm": False, "limit": None,
     "outputs": "windrunner_candidates.png/.csv, run_settings.json"},
    {"name": "Ground check", "args": ["ground_check.py"], "llm": False, "limit": 10,
     "outputs": "ground_check column in windrunner_candidates.csv"},
    {"name": "Soil check", "args": ["soil.py"], "llm": False, "limit": 10,
     "outputs": "soil_check column in windrunner_candidates.csv"},
    {"name": "Road check", "args": ["roads.py"], "llm": False, "limit": 10,
     "outputs": "road_check column in windrunner_candidates.csv"},
    {"name": "Land check", "args": ["land.py"], "llm": False, "limit": 10,
     "outputs": "land_check column in windrunner_candidates.csv"},
    {"name": "Airspace check", "args": ["airspace.py"], "llm": False, "limit": 10,
     "outputs": "airspace_check column in windrunner_candidates.csv"},
    {"name": "Water check", "args": ["water.py"], "llm": False, "limit": 10,
     "outputs": "flood_check and wetlands columns in windrunner_candidates.csv"},
    {"name": "Site report (LLM)", "args": ["site_report.py"], "llm": True, "limit": 10,
     "outputs": "site_report.md"},
    {"name": "Agent tuner (LLM)", "args": ["agent_tuner.py"], "llm": True, "limit": 20,
     "outputs": "agent_summary.md, agent_trace.json, agent_best_sites.png/.csv"},
    {"name": "Digital thread", "args": ["digital_thread.py"], "llm": "optional", "limit": 10,
     "outputs": "thread_report.md, traceability.csv, test_cases.json, thread_sites.png/.csv"},
    {"name": "Surrogate model (ML)", "args": ["surrogate_model.py"], "llm": False, "limit": None,
     "outputs": "surrogate_report.md, surrogate_trends.png, surrogate_runs.csv"},
    {"name": "Validation", "args": ["validate.py"], "llm": False, "limit": 30,
     "outputs": "validation_report.md, validation_runways.csv, validation_heldout.csv, validation_picks.csv"},
    # Always last: gathers whatever the steps above produced into one file (missing parts are noted).
    {"name": "Combined report", "args": ["build_report.py"], "llm": False, "limit": None,
     "outputs": "project_report.md"},
]
# These study the method rather than a place, so they only run for Limon.
LIMON_ONLY_STEPS = ("Agent tuner (LLM)", "Surrogate model (ML)", "Combined report")
TESTS = {"name": "Tests", "args": ["-m", "unittest", "discover", "tests"], "llm": False, "limit": None,
         "outputs": ""}


def llm_available():
    """True if an API key is set. Importing llm.py loads .env first, so a key there counts."""
    import llm  # noqa: F401
    return bool(os.environ.get("NVIDIA_API_KEY"))


def plan(use_llm, skip_ml=False, run_tests=False, elsewhere=False):
    """
    Decide which steps to run. Returns (steps to run, [(skipped step name, reason)]).
    With the LLM off, the LLM-only steps are skipped and the digital thread gets --no-llm
    (it then runs in seconds, so it no longer needs a time limit).
    elsewhere = True means a place other than Limon.
    """
    steps, skipped = [], []
    for step in STEPS:
        if elsewhere and step["name"] in LIMON_ONLY_STEPS:
            skipped.append((step["name"], "runs for Limon only"))
        elif step["llm"] is True and not use_llm:
            skipped.append((step["name"], "LLM off"))
        elif step["name"].startswith("Surrogate") and skip_ml:
            skipped.append((step["name"], "--skip-ml"))
        elif step["llm"] == "optional" and not use_llm:
            steps.append({**step, "args": step["args"] + ["--no-llm"], "limit": None})
        else:
            steps.append(step)
    if run_tests and not elsewhere:      # the tests check Limon's results
        steps.append(TESTS)
    return steps, skipped


def stop(proc):
    """
    Stop a step that ran past its limit. On Windows the venv's python.exe is a small launcher that
    starts the real Python as a second process, so the whole process tree has to be stopped
    (taskkill /T), or the real one would keep running in the background.
    """
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    proc.wait()


def run_step(step):
    """Run one step with its output shown live. Returns (result text, seconds taken)."""
    cmd = [sys.executable, "-u", *step["args"]]       # -u: show output immediately, not in chunks
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=HERE)
    try:
        code = proc.wait(timeout=step["limit"] * 60 if step["limit"] else None)
        result = "OK" if code == 0 else f"FAILED (exit code {code})"
    except subprocess.TimeoutExpired:
        stop(proc)
        result = f"STOPPED after {step['limit']} min (stuck, likely a network problem)"
    except KeyboardInterrupt:                          # Ctrl+C: stop this step too, then quit
        stop(proc)
        raise
    return result, time.time() - start


def fmt_time(seconds):
    m, s = divmod(int(round(seconds)), 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def main():
    args = parse_args()
    if args.place:
        lat, lon, name = args.place
        os.environ[place.PLACE_ENV] = f"{lat},{lon}"      # every step reads these when it starts (place.py)
        os.environ[place.NAME_ENV] = name
        print(f"Place: {name} ({lat}, {lon}). Results go to {place.folder_name(lat, lon)}\n")
    use_llm = not args.no_llm and llm_available()
    if not args.no_llm and not use_llm:
        print("No NVIDIA_API_KEY found (in .env or the terminal), so the LLM steps will be skipped.\n")
    steps, skipped = plan(use_llm, args.skip_ml, args.tests, elsewhere=bool(args.place))
    print_plan(steps, skipped)
    if args.dry_run:
        return
    results = run_steps(steps)
    failed = print_summary(steps, skipped, results)
    sys.exit(1 if failed else 0)


def parse_args():
    ap = argparse.ArgumentParser(description="Run the whole project in order.")
    ap.add_argument("--no-llm", action="store_true", help="skip the LLM steps (offline, fast)")
    ap.add_argument("--skip-ml", action="store_true", help="skip the surrogate model")
    ap.add_argument("--tests", action="store_true", help="run the test suite at the end")
    ap.add_argument("--dry-run", action="store_true", help="show the plan without running anything")
    ap.add_argument("--place", type=place_argument, metavar="PLACE",
                    help='another place in the lower 48 states: "Sweetwater, TX" or "32.47,-100.41"')
    return ap.parse_args()


def place_argument(text):
    """place.find(), with its message shown by argparse instead of a generic 'invalid value'."""
    try:
        return place.find(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def print_plan(steps, skipped):
    print("Plan:")
    for i, step in enumerate(steps, 1):
        limit = f"  (stopped after {step['limit']} min if stuck)" if step["limit"] else ""
        print(f"  {i}. {step['name']:22s} python {' '.join(step['args'])}{limit}")
    for name, reason in skipped:
        print(f"  -  {name:22s} skipped ({reason})")


def run_steps(steps):
    """Run the steps in order. Returns [(step, result text, seconds)] for the steps that ran."""
    results = []
    for i, step in enumerate(steps, 1):
        heading = f"[{i}/{len(steps)}] {step['name']}: python {' '.join(step['args'])}"
        print(f"\n{BANNER}\n{heading}\n{BANNER}", flush=True)
        result, seconds = run_step(step)
        results.append((step, result, seconds))
        if i == 1 and result != "OK":
            # Everything after step 1 needs the same map data, so if it can't run, nothing else can.
            print("\nThe GIS screen failed, and every other step needs its data, so stopping here.")
            break
    return results


def print_summary(steps, skipped, results):
    """The table at the end: what worked, what failed, what never ran. Returns what didn't finish."""
    not_run = steps[len(results):]
    print(f"\n{BANNER}\nSummary\n{BANNER}")
    for step, result, seconds in results:
        print(f"  {result:14s} {step['name']:22s} {fmt_time(seconds):>8s}   {step['outputs']}")
    for step in not_run:
        print(f"  {'not run':14s} {step['name']}")
    for name, reason in skipped:
        print(f"  {'skipped':14s} {name:22s} {'':8s}   ({reason})")
    failed = [s["name"] for s, r, _ in results if r != "OK"] + [s["name"] for s in not_run]
    if failed:
        print(f"\nNot everything finished: {', '.join(failed)}. "
              "Scroll up to that step's output for the reason.")
    return failed


if __name__ == "__main__":
    main()
