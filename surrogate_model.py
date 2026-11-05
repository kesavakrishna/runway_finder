"""
Machine learning on simulation data: a SURROGATE MODEL of the airstrip screen.
(Run order: step 6 in README.md. No LLM is involved; this is classic machine learning.)

WHAT IS A SURROGATE MODEL?
  A surrogate is a fast stand-in for a slow simulation. You run the real simulation many times
  with different settings, then train a machine-learning model on those runs to predict the
  simulation's answer for settings it has never seen, in milliseconds instead of seconds (or hours).
  Engineers use them for trade studies, sensitivity analysis, and design optimization, where you
  need thousands of what-ifs but can only afford a few hundred real runs.

WHAT THIS SCRIPT DOES
  1. Design of experiments: pick ~150 combinations of 5 settings that cover the design space evenly
     (a Latin hypercube, explained in sample_settings()).
  2. Run the REAL GIS screen for every combination and record how many sites it finds.
     The results are saved to surrogate_runs.csv, so this slow step only happens once.
  3. Train three models and compare them honestly with cross-validation (explained in
     compare_models()): a do-nothing baseline, a straight-line model, and a random forest.
  4. Ask the trained model questions:
       - which settings matter most?   (permutation importance)
       - how does each setting move the answer?   (trend curves)
  5. A trade study: how many sites remain if the strip must be longer than 1,830 m? The surrogate
     answers instantly, and the real simulation then checks its answers.

THE PROJECT'S RULE STILL HOLDS: the simulation computes every real number; the surrogate only
PREDICTS, and its predictions are checked against real runs before anyone relies on them.

Outputs: surrogate_runs.csv (the dataset), surrogate_report.md, surrogate_trends.png

Run:
  python surrogate_model.py              # reuses surrogate_runs.csv if it exists
  python surrogate_model.py --fresh      # rerun all the simulations
  python surrogate_model.py --runs 300   # a bigger dataset
"""

import argparse
import contextlib
import io
import os
import time

import numpy as np
import pandas as pd

import windrunner_strip_finder as w
from agent_tuner import BOUNDS as AGENT_BOUNDS

# ============================================================================= THE DESIGN SPACE
# The 5 settings the surrogate learns about, with the range each may take. The first four are the
# same ranges the agent is allowed to use; strip length is added because it's set by a requirement
# (REQ-001), which makes "what if the requirement changed?" a question we can answer.
BOUNDS = {**AGENT_BOUNDS, "strip_length_m": (1500, 2500)}
FEATURES = list(BOUNDS)            # the model's inputs
TARGET = "n_sites"                 # what it predicts: how many distinct sites the screen finds

# The screen normally stops at 15 sites (TOP_N). For the study we lift that cap, so the model
# learns how many sites really exist instead of seeing "15" whenever there are more.
TOP_N_FOR_STUDY = 100

RUNS_FILE = "surrogate_runs.csv"

# Readable names for the report and the charts.
LABELS = {
    "max_slope_pct": "Max slope per 30 m square (%)",
    "min_separation_m": "Min separation between sites (m)",
    "max_dist_to_turbine_m": "Max distance to a turbine (m)",
    "min_turbine_clearance_m": "Min clearance from a turbine (m)",
    "strip_length_m": "Strip length (m)",
}


# ============================================================================= STEPS 1-2: THE DATASET
def sample_settings(n, seed=0):
    """
    Choose n combinations of the 5 settings that cover the design space evenly.

    Picking every combination at random can leave gaps and clumps. A LATIN HYPERCUBE avoids that:
    each setting's range is cut into n equal slices, and every slice is used exactly once. With
    150 runs, each setting is tried at 150 different, evenly spread values, while the combinations
    between settings are still mixed randomly. It's a standard design-of-experiments method.
    """
    from scipy.stats import qmc
    unit = qmc.LatinHypercube(d=len(BOUNDS), seed=seed).random(n)      # n points in a 0-1 cube
    lo = [b[0] for b in BOUNDS.values()]
    hi = [b[1] for b in BOUNDS.values()]
    points = qmc.scale(unit, lo, hi)                                   # stretch each axis to its range
    return [dict(zip(FEATURES, map(float, row))) for row in points]


def run_screen(prep, settings):
    """Run the real GIS screen with these settings, without its usual printout."""
    with contextlib.redirect_stdout(io.StringIO()):
        sites, stats, _ = w.run(prep, {**settings, "top_n": TOP_N_FOR_STUDY})
    return stats


def simulate(prep, settings_list, save_to=None):
    """
    Run the real screen once per settings combination. Returns one table row per run.
    If save_to is a file name, each run is added to that file THE MOMENT IT FINISHES, so if the
    laptop sleeps or the program is stopped, every finished run is kept and the next start resumes.
    """
    rows, start = [], time.time()
    for i, s in enumerate(settings_list, 1):
        stats = run_screen(prep, s)
        row = {**s, "n_sites": stats["n_sites"],
               "worst_mean_slope_pct": stats.get("worst_mean_slope_pct"),
               "median_nearest_turbine_m": stats.get("median_nearest_turbine_m")}
        rows.append(row)
        if save_to:   # append one line; write the column names only if the file is new
            pd.DataFrame([row]).to_csv(save_to, mode="a", header=not os.path.exists(save_to), index=False)
        if i % 10 == 0 or i == len(settings_list):
            print(f"  {i}/{len(settings_list)} runs ({time.time() - start:.0f} s)", flush=True)
    return pd.DataFrame(rows)


def finished_runs(path, design):
    """
    How many runs of this design are already saved in `path`, so they can be skipped.
    The design is the same every time for the same --runs (the Latin hypercube uses a fixed seed),
    so the saved rows must match its first k settings exactly. Anything else (a different --runs,
    or an edited range) means the file belongs to a different design, and 0 is returned.
    """
    if not os.path.exists(path):
        return 0
    done = pd.read_csv(path)
    k = len(done)
    if k == 0 or k > len(design):
        return 0
    expected = pd.DataFrame(design[:k])[FEATURES].to_numpy()
    return k if np.allclose(done[FEATURES].to_numpy(), expected) else 0


# ============================================================================= STEP 3: TRAIN AND COMPARE
def make_models():
    """
    The three candidates, from simplest to most flexible:
      Baseline           ignores the settings and always predicts the average. Any useful model
                         must beat it; if it can't, the settings don't predict anything.
      Linear regression  fits a straight-line effect for each setting. Fast and easy to explain,
                         but it can't bend: it can't capture "no effect until a threshold, then a drop".
      Random forest      averages hundreds of decision trees, each a chain of if/else questions
                         learned from the data ("is the slope limit above 1.2%? then..."). It can
                         capture curves, thresholds, and settings that interact.
    """
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression
    return {
        "Baseline (always predicts the average)": DummyRegressor(),
        "Linear regression": LinearRegression(),
        "Random forest": RandomForestRegressor(n_estimators=300, random_state=0),
    }


def compare_models(df, folds=5):
    """
    Score each model on runs it has NOT seen, using cross-validation.

    Scoring a model on the same runs it learned from is like grading a student on the exact
    questions they studied: it looks great and proves nothing. CROSS-VALIDATION splits the runs
    into 5 groups, trains on 4 and tests on the 5th, and repeats so every run is tested once.
    Two scores per model:
      R^2   1.0 = perfect, 0 = no better than the baseline, below 0 = worse than the baseline
      MAE   mean absolute error: on average, how many sites the prediction is off by

    Returns (scores per model, the random forest's out-of-sample prediction for every run).
    """
    from sklearn.model_selection import KFold, cross_val_predict, cross_validate
    X, y = df[FEATURES], df[TARGET]
    cv = KFold(folds, shuffle=True, random_state=0)
    scores = {}
    for name, model in make_models().items():
        r = cross_validate(model, X, y, cv=cv, scoring=("r2", "neg_mean_absolute_error"))
        scores[name] = {"r2": float(r["test_r2"].mean()), "r2_spread": float(r["test_r2"].std()),
                        "mae": float(-r["test_neg_mean_absolute_error"].mean())}
    predicted = cross_val_predict(make_models()["Random forest"], X, y, cv=cv)
    return scores, predicted


# ============================================================================= STEP 4: ASK THE MODEL
def importance(df):
    """
    Which settings matter most? PERMUTATION IMPORTANCE: train on 75% of the runs, then on the other
    25%, shuffle one setting's column (scrambling what it says) and measure how much worse the
    predictions get. Scrambling an important setting hurts a lot; scrambling a useless one
    changes nothing. Returns (setting, mean drop in R^2, spread over 30 shuffles), most important first.
    """
    from sklearn.inspection import permutation_importance
    from sklearn.model_selection import train_test_split
    X, y = df[FEATURES], df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)
    model = make_models()["Random forest"].fit(X_train, y_train)
    r = permutation_importance(model, X_test, y_test, n_repeats=30, random_state=0)
    ranked = sorted(zip(FEATURES, r.importances_mean, r.importances_std), key=lambda t: -t[1])
    return [(f, float(m), float(s)) for f, m, s in ranked]


def trend(model, X, feature, n=25):
    """
    How does one setting move the answer, on average? (Known as partial dependence.)
    For each of n values across the setting's range: set that column to the value in EVERY run,
    keep the other settings as they were, predict, and average. That isolates this one setting's
    effect from the others. Returns (the n values, the average predicted site count at each).
    """
    grid = np.linspace(*BOUNDS[feature], n)
    averages = []
    for v in grid:
        X_v = X.copy()
        X_v[feature] = v
        averages.append(float(model.predict(X_v).mean()))
    return grid, np.array(averages)


# ============================================================================= STEP 5: TRADE STUDY
def length_trade_study(model, prep, lengths=(1500, 1700, 1830, 2000, 2200, 2400, 2500)):
    """
    What if REQ-001 demanded a longer strip? With every other setting at the screen's default,
    the surrogate predicts the site count for each length instantly. Then the real simulation is
    run at the same lengths, to check the surrogate before anyone relies on it.
    Returns rows of (length, predicted sites, real sites).
    """
    defaults = {k: float(w.DEFAULT_SETTINGS[k]) for k in FEATURES if k != "strip_length_m"}
    rows = []
    for length in lengths:
        x = pd.DataFrame([{**defaults, "strip_length_m": float(length)}])[FEATURES]
        predicted = float(model.predict(x)[0])
        real = run_screen(prep, {**defaults, "strip_length_m": float(length)})["n_sites"]
        rows.append((length, predicted, real))
    return rows


# ============================================================================= OUTPUTS
# Chart styling: one series in one color, thin marks, light gridlines, text in ink colors.
COLOR = "#2a78d6"        # the single data color
INK, INK_2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE = "#e1e0d9", "#c3c2b7", "#fcfcfb"


def _style(ax):
    """Apply the recessive chart chrome: hairline grid and axes, muted tick labels."""
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=MUTED, labelcolor=INK_2, labelsize=8, length=3)


def save_chart(df, predicted, trends, path="surrogate_trends.png"):
    """
    One figure, six panels:
      top left       predicted vs. real site count for every run (out-of-sample, from cross-validation).
                     Points on the diagonal line are perfect predictions.
      other five     the trend curve for each setting, on a shared y-axis so the size of each
                     setting's effect can be compared directly. The vertical line marks the default.
    """
    import matplotlib
    matplotlib.use("Agg")                     # draw to a file, no window
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]

    fig = plt.figure(figsize=(12, 7.6), facecolor=SURFACE)
    grid = fig.add_gridspec(2, 3, hspace=0.42, wspace=0.28, top=0.86)
    fig.text(0.06, 0.955, "Surrogate model of the airstrip screen", color=INK, fontsize=12)
    fig.text(0.06, 0.92, "Top left: accuracy on runs the model never saw.  Other panels: average predicted "
             "site count as one setting varies (the others unchanged); the vertical line is the default.",
             color=INK_2, fontsize=9)

    ax = fig.add_subplot(grid[0, 0])
    _style(ax)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))     # site counts are whole numbers
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    top = max(df[TARGET].max(), predicted.max()) * 1.05
    ax.plot([0, top], [0, top], color=MUTED, linewidth=0.8)
    ax.scatter(df[TARGET], predicted, s=30, color=COLOR, edgecolor=SURFACE, linewidth=1.0, zorder=3)
    ax.set_xlim(0, top); ax.set_ylim(0, top)
    ax.set_xlabel("Real sites (simulation)", color=INK_2, fontsize=9)
    ax.set_ylabel("Predicted sites (surrogate)", color=INK_2, fontsize=9)
    ax.set_title("Predictions on runs the model never saw", color=INK, fontsize=10, loc="left")

    trend_axes = []
    for i, feature in enumerate(FEATURES):
        r, c = divmod(i + 1, 3)
        ax = fig.add_subplot(grid[r, c], sharey=trend_axes[0] if trend_axes else None)
        trend_axes.append(ax)
        _style(ax)
        x, y = trends[feature]
        ax.plot(x, y, color=COLOR, linewidth=2)
        default = w.DEFAULT_SETTINGS[feature]
        ax.axvline(default, color=MUTED, linewidth=0.8)
        # label at the bottom of the panel, where the curve rarely is, so the two don't collide
        ax.annotate("default", (default, 0), xycoords=("data", "axes fraction"), xytext=(3, 4),
                    textcoords="offset points", color=MUTED, fontsize=8)
        ax.set_xlabel(LABELS[feature], color=INK_2, fontsize=9)
        if c == 0:
            ax.set_ylabel("Predicted sites (average)", color=INK_2, fontsize=9)
    trend_axes[0].set_ylim(bottom=0)
    trend_axes[0].yaxis.set_major_locator(MaxNLocator(integer=True))
    fig.savefig(path, dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    print("Saved", path)


def error_by_size(df, predicted, bins=((0, 5), (6, 15), (16, None))):
    """
    The average miss, split by how many sites the real screen found. An overall average can hide
    that a model is good for common cases and poor for rare ones. Returns (label, runs, average miss).
    """
    miss = np.abs(np.asarray(predicted) - df[TARGET].to_numpy())
    rows = []
    for lo, hi in bins:
        mask = (df[TARGET] >= lo) & (df[TARGET] <= (hi if hi is not None else np.inf))
        if mask.any():
            rows.append((f"{lo}-{hi}" if hi is not None else f"{lo}+", int(mask.sum()), float(miss[mask].mean())))
    return rows


def write_report(df, scores, ranked, trends, trade, predicted, path="surrogate_report.md"):
    """Write surrogate_report.md: every number behind the chart, as tables, plus the limits."""
    best = scores["Random forest"]
    by_size = error_by_size(df, predicted)
    # The headline numbers, all computed from the results above (nothing here is typed in by hand).
    (top, top_drop, _), (_, next_drop, _) = ranked[0], ranked[1]
    top_x, top_y = trends[top]
    misses = [pred - real for _, pred, real in trade]
    if all(m > 0 for m in misses) or all(m < 0 for m in misses):
        word = "over" if misses[0] > 0 else "under"
        bias = (f"The surrogate {word}-predicts at every length (by {np.mean(np.abs(misses)):.1f} sites on average): "
                f"from {trade[0][0]:,} to {trade[-1][0]:,} m it predicts {trade[0][1]:.1f} -> {trade[-1][1]:.1f} sites, "
                f"while the real screen finds {trade[0][2]} -> {trade[-1][2]}.")
    else:
        bias = f"Its misses go both ways, {min(misses):+.1f} to {max(misses):+.1f} sites."
    L = ["# Surrogate model of the airstrip screen", "",
         "A machine-learning model trained on runs of the real GIS screen, to predict how many distinct "
         "sites it finds for any combination of 5 settings.", "",
         "## Key findings", "",
         f"- **Accuracy:** on runs it never saw, the random forest scores R² {best['r2']:.2f} and is off by "
         f"{best['mae']:.1f} sites on average, against {scores['Linear regression']['r2']:.2f} for a straight-line model. "
         f"But the miss grows with the answer: {by_size[0][2]:.1f} sites when the real count is {by_size[0][0]}, "
         f"{by_size[-1][2]:.1f} when it's {by_size[-1][0]} (only {by_size[-1][1]} such runs to learn from).",
         f"- **{LABELS[top]} matters most by far:** scrambling it drops R² by {top_drop:.2f}, versus {next_drop:.2f} "
         f"for the next setting. Across its range the average predicted site count goes from {top_y[0]:.1f} to "
         f"{top_y[-1]:.1f}.",
         f"- **The real-screen check caught a bias:** {bias[0].lower() + bias[1:]}", "",
         "## The dataset", "",
         f"{len(df)} runs of the real screen, chosen by a Latin hypercube across these ranges "
         f"(the site cap was lifted to {TOP_N_FOR_STUDY}):", "",
         "| Setting | Range | Default |", "|---|---|---|"]
    for f in FEATURES:
        L.append(f"| {LABELS[f]} | {BOUNDS[f][0]:g} to {BOUNDS[f][1]:g} | {w.DEFAULT_SETTINGS[f]:g} |")
    L += ["", f"Sites found per run: {df[TARGET].min()} to {df[TARGET].max()} "
          f"(median {df[TARGET].median():g}).", "",
          "## Which model predicts best (5-fold cross-validation, on runs each model never saw)", "",
          "| Model | R² (1 = perfect, 0 = no better than the average) | Average error (sites) |",
          "|---|---|---|"]
    for name, s in scores.items():
        L.append(f"| {name} | {s['r2']:.2f} (± {s['r2_spread']:.2f}) | {s['mae']:.1f} |")
    L += ["", "The random forest's miss, split by how many sites the real screen found:", "",
          "| Real site count | Runs | Average miss (sites) |", "|---|---|---|"]
    L += [f"| {label} | {n} | {m:.1f} |" for label, n, m in by_size]
    L += ["", "Most runs find few sites, so the model has seen few examples of large counts and is least "
          "accurate there. More runs in that region would help.", "",
          "## Which settings matter most (permutation importance, random forest)", "",
          "How much worse the predictions get (drop in R²) when one setting is scrambled. A drop above 1 is "
          "possible: it means that with this setting scrambled, the predictions are far worse than just "
          "guessing the average.", "",
          "| Rank | Setting | Drop in R² |", "|---|---|---|"]
    for i, (f, m, s) in enumerate(ranked, 1):
        L.append(f"| {i} | {LABELS[f]} | {m:.2f} (± {s:.2f}) |")
    L += ["", "## How each setting moves the answer (trend curves)", "",
          "The average predicted site count at the low end, middle, and high end of each range "
          "(the numbers behind the chart):", "",
          "| Setting | Low | Middle | High |", "|---|---|---|---|"]
    for f in FEATURES:
        x, y = trends[f]
        mid = len(x) // 2
        L.append(f"| {LABELS[f]} | {y[0]:.1f} at {x[0]:g} | {y[mid]:.1f} at {x[mid]:g} | {y[-1]:.1f} at {x[-1]:g} |")
    L += ["", "![Surrogate trends](surrogate_trends.png)", "",
          "## Trade study: what if the strip had to be longer? (REQ-001)", "",
          "Every other setting at the screen's default. The surrogate predicts; the real screen checks.", "",
          "| Strip length (m) | Surrogate predicts | Real screen finds | Off by |", "|---|---|---|---|"]
    for length, pred, real in trade:
        L.append(f"| {length:,} | {pred:.1f} | {real} | {pred - real:+.1f} |")
    L += ["", bias,
          "Good on average is not the same as good at one particular point. A likely reason here: the default slope "
          "limit sits where the site count changes fastest with slope, and 150 runs spread over 5 settings leave few "
          "runs near this exact combination, so nearby runs with more sites pull the prediction around. The usual "
          "fix is to add real runs concentrated around the point you care about (adaptive sampling), and this check "
          "is how you find out that you need to.", "",
          "## Limits", "",
          "- **Here the real screen takes seconds**, so the surrogate is a demonstration of the method. It pays "
          "off when each real run takes hours (CFD, structural analysis), and the same steps apply.",
          "- **It's only valid inside the sampled ranges and for this area.** Outside them it isn't extrapolating "
          "physics, it's guessing.",
          "- **It predicts, it doesn't decide.** Its answers are approximate, so anything important is re-run "
          "with the real screen, as the trade study does above.",
          "- **The site count jumps in whole steps** (a site either fits or it doesn't), so some error is "
          "unavoidable for a smooth model.", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Saved", path)


# ============================================================================= MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=150, help="how many real simulation runs to train on")
    ap.add_argument("--fresh", action="store_true", help=f"ignore {RUNS_FILE} and rerun the simulations")
    args = ap.parse_args()

    prep = w.prepare()
    # Steps 1-2: the dataset. Like the map cache, the runs are saved so the slow part happens once,
    # and saved one at a time, so an interrupted campaign resumes instead of starting over.
    design = sample_settings(args.runs)
    if args.fresh and os.path.exists(RUNS_FILE):
        os.remove(RUNS_FILE)         # only deleted when you ask for it
    done = finished_runs(RUNS_FILE, design)
    if done == 0 and os.path.exists(RUNS_FILE):
        # Saved runs from a different design. They cost real simulation time, so never delete them silently.
        raise SystemExit(f"{RUNS_FILE} holds runs from a different design (another --runs value?). Use the same "
                         "--runs as before, or --fresh to delete them and start over.")
    if done < len(design):
        print(f"Running the real screen {len(design) - done} times (a few seconds each)"
              + (f", resuming after {done} saved runs" if done else "") + "...")
        simulate(prep, design[done:], save_to=RUNS_FILE)
    else:
        print(f"Loaded {done} runs from {RUNS_FILE} (use --fresh to rerun them)")
    df = pd.read_csv(RUNS_FILE)

    # Step 3: compare the models fairly.
    scores, predicted = compare_models(df)
    for name, s in scores.items():
        print(f"  {name:40s} R^2 {s['r2']:5.2f}   average error {s['mae']:.1f} sites")

    # Step 4: train the final model on every run, then ask it questions.
    model = make_models()["Random forest"].fit(df[FEATURES], df[TARGET])
    ranked = importance(df)
    trends = {f: trend(model, df[FEATURES], f) for f in FEATURES}

    # Step 5: the trade study, checked against the real screen.
    trade = length_trade_study(model, prep)

    save_chart(df, predicted, trends)
    write_report(df, scores, ranked, trends, trade, predicted)


if __name__ == "__main__":
    main()
