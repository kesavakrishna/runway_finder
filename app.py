"""
The demo app: the whole project on one screen.
Run:
  streamlit run app.py          (then open the address it prints, usually http://localhost:8501)

  Screen      move the settings and the real screen re-runs (about a second): the map, the sites, the
              requirements check (watch a requirement fail as you break it), and any site's aerial photo
  Ask         ask the project a question; the agent answers from tools, and the checks run on its answer
  Review      flag a wrong sentence in the site report, see whether a check catches it, approve lessons
  Validation  how the screen did against real runways and bare-earth heights, before and after the fix
  Scans       the whole-state scans (scan_state.py): filter by state or problem, see any site's checks

The sidebar picks the place. Screening a new one downloads its maps (under a minute); its site report and
validation appear once run_all.py --place has made them.

The app computes nothing itself: it reads through project_data.py (the data layer) or calls the
project's own code. The Ask and Review tabs need the LLM (NVIDIA_API_KEY); the rest works offline.
"""

import glob
import os

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from pyproj import Transformer

import aerial
import ask_project
import change_log
import digital_thread as dt
import feedback_loop as fl
import ground_check as gc
import place
import project_data as pdata
import airspace
import land
import roads
import soil
import water
import scan_state
import windrunner_strip_finder as w

# The sliders: setting -> (label, lowest, highest, step). A float step makes a decimal slider.
SLIDERS = {
    "max_slope_pct": ("Max slope per 30 m square (%)", 0.8, 2.0, 0.1),
    "min_separation_m": ("Min separation between sites (m)", 2000, 10000, 500),
    "max_dist_to_turbine_m": ("Max distance to a turbine (m)", 3000, 20000, 1000),
    "min_turbine_clearance_m": ("Min clearance from a turbine (m)", 500, 3000, 100),
    "strip_length_m": ("Strip length (m)", 1500, 3500, 50),
    "smooth_squares": ("Smooth heights over N x N squares (1 = off)", 1, 5, 2),
    "allow_rough_pct": ("Rough squares allowed under a strip (%)", 0, 10, 1),
    "allow_wet_pct": ("Flood-prone soil allowed under a strip (%, 100 = ignore soil)", 0, 100, 5),
}
SITE_COLUMNS = ["rank", "approx_runway", "mean_slope_pct", "end_to_end_grade_pct", "elevation_m",
                "nearest_turbine_m", "part77_penetrations", "wind_coverage_pct", "flood_soil_pct",
                "obstacle_penetrations"]
CHECK_COLUMNS = ["ground_check", "earthwork_m3", "soil_check", "soil_wet_pct", "soil_main", "soil_strength",
                 "soil_subgrade", "road_check", "roads_crossing", "land_check", "airspace_check", "flood_check", "wetlands"]
STATUS_COLOR = {"PASS": "green", "PASS (by design)": "green", "FAIL": "red"}


# ============================================================================= THE SCREEN
@st.cache_resource(show_spinner="Loading the maps (a new place takes about half a minute)...")
def prepared(center):
    """The maps of the current place. `center` is only the cache's label, so each place keeps its own."""
    return w.prepare()


@st.cache_data(show_spinner="Running the screen...")
def run_screen(center, settings_items):
    """The real screen. Cached per place and settings, so going back to earlier settings is instant."""
    sites, stats, fits = w.run(prepared(center), dict(settings_items))
    return sites, stats, fits


def place_sidebar():
    """
    Choose a place screened before, or type a new one; everything after this reads that place's files.
    shortcut: the place is one setting for the whole app, so two people using it at once would switch each
    other's place. Pass the place through as an argument before hosting it for several users.
    """
    st.sidebar.header("Place")
    typed = st.sidebar.text_input("Screen a new place", placeholder="Sweetwater, TX", key="new_place")
    if typed and typed != st.session_state.get("last_typed"):
        try:
            lat, lon, name = place.find(typed)
            st.session_state.setdefault("found_places", {})[name] = (lat, lon)
            st.session_state["place"] = name
            st.session_state["last_typed"] = typed
        except (ValueError, OSError) as e:      # no such place, or no internet
            st.sidebar.error(str(e))
    places = {**place.screened(), **st.session_state.get("found_places", {})}
    name = st.sidebar.selectbox("Place", list(places), key="place")
    place.use(places[name], name)


def settings_sidebar():
    st.sidebar.header("Screen settings")
    settings = {}
    for key, (label, lo, hi, step) in SLIDERS.items():
        start = type(step)(w.DEFAULT_SETTINGS[key])
        settings[key] = st.sidebar.slider(label, lo, hi, start, step, key=key)
    st.sidebar.caption("Defaults come from the screen; the requirements panel shows what each change breaks.")
    return settings


def requirements_panel(settings, sites):
    """The digital thread's check of this exact run: every modeled requirement, pass or fail."""
    model = dt.parse_model(pdata.load("model"))
    st.subheader("Requirements check")
    for rid, (status, detail) in sorted(dt.check_run(model, settings, sites).items()):
        color = STATUS_COLOR.get(status, "gray")
        st.markdown(f"**{rid}** :{color}[{status}]: {detail}")


def check_columns(sites):
    """The ground and map checks of the sites checked in this session (blank if not checked yet)."""
    checked = st.session_state.setdefault("checks", {})
    keys = [(s["x"], s["y"], s["angle_deg"], s["strip_length_m"]) for s in sites]
    if st.button("Check the ground, soil, roads, land, airspace and water at these sites (downloads, cached)"):
        to_lonlat = Transformer.from_crs(place.UTM_CRS, "EPSG:4326", always_xy=True)
        try:
            for key, s in zip(keys, sites):
                m = gc.site_flatness(s["x"], s["y"], s["angle_deg"], s["strip_length_m"], to_lonlat)
                checked[key] = {"ground_check": gc.verdict(m),
                                "earthwork_m3": m["earthwork_m3"] if m else None}
            for check in (soil, roads, land, airspace, water):
                for key, found in zip(keys, check.check_sites(sites)):
                    checked[key].update(found)
        except Exception as e:  # no internet, or the data service is down: say so, keep the app running
            st.warning(f"A check failed ({type(e).__name__}); try again when online.")
    return pd.DataFrame([checked.get(key, {}) for key in keys], columns=CHECK_COLUMNS)


def screen_tab():
    settings = settings_sidebar()
    prep = prepared(place.CENTER)
    if not w.has_turbines_on_map(prep):
        st.warning(f"There are no wind turbines around {place.NAME}, so there is no wind farm to serve.")
        return
    sites, stats, fits = run_screen(place.CENTER, tuple(sorted(settings.items())))
    left, right = st.columns([3, 2])
    with left:
        fig = w.map_figure(prep["dem"], fits, sites, prep["xs"], prep["ys"], prep["turbines"])
        st.pyplot(fig)
        plt.close(fig)
    with right:
        st.metric("Sites found", stats["n_sites"])
        requirements_panel(stats["settings"], sites)
    if sites:
        # reindex, not [...]: a column whose data didn't download (wind, say) shows blank instead of crashing
        table = pd.DataFrame(sites).reindex(columns=SITE_COLUMNS).join(check_columns(sites))
        st.dataframe(table, hide_index=True)
        aerial_photo(sites)


def aerial_photo(sites):
    """The photo check: a person spots fences, roads and buildings the maps can't see."""
    rank = st.selectbox("Aerial photo of site", [s["rank"] for s in sites])
    if st.button("Show aerial photo (downloads once, then cached)"):
        s = next(s for s in sites if s["rank"] == rank)
        try:
            st.image(aerial.site_photo(s["x"], s["y"], s["angle_deg"], s["strip_length_m"]))
        except Exception as e:  # no internet, or no photo here: say so, keep the app running
            st.warning(f"Couldn't get the photo ({type(e).__name__}: {e}).")


# ============================================================================= ASK
def show_answer(result):
    st.write(result["answer"])
    for number, context in result["unverified_numbers"]:
        st.warning(f"Number check: {number} isn't in any tool result (...{context}...)")
    for part, why in result["wrong_comparisons"]:
        st.warning(f"Comparison check: \"{part}\": {why}")
    with st.expander("How this was answered"):
        for c in result["calls"]:
            st.code(f"{c['tool']}({c['args']})", language=None)
        for s in result["sources"]:
            st.caption(f"Source: {s['file']}, updated {s['updated']}")
        if not result["unverified_numbers"] and not result["wrong_comparisons"]:
            st.caption("Every number in the answer came from a tool result.")


def ask_tab():
    st.caption("The agent answers by calling tools on the project's data; it computes nothing itself. "
               "Try: \"Which rough sites are within 2 km of a turbine?\"")
    history = st.session_state.setdefault("chat", {}).setdefault(place.NAME, [])     # one chat per place
    question = st.chat_input("Ask about the project")
    if question:
        with st.spinner("The agent is calling tools..."):
            history.append((question, ask_project.ask(question)))
    for q, result in history:
        st.chat_message("user").write(q)
        with st.chat_message("assistant"):
            show_answer(result)


# ============================================================================= REVIEW
def flag_form():
    with st.form("flag", clear_on_submit=True):
        sentence = st.text_area("A sentence from the report that's wrong")
        why = st.text_input("Why it's wrong")
        if st.form_submit_button("Flag it") and sentence and why:
            st.success(f"Saved as {fl.add(sentence, why)}. Diagnose it below.")


def feedback_table():
    rows = []
    for e in fl.read(fl.FEEDBACK_FILE, "feedback"):
        d = e["diagnosis"] or {}
        caught = " and ".join(d.get("caught_by") or [])
        outcome = f"caught by the {caught}" if caught else (d.get("category") or "not diagnosed yet")
        rows.append({"id": e["id"], "sentence": e["sentence"], "why": e["why"], "diagnosis": outcome})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)


def lessons_list():
    st.subheader("Lessons")
    lessons = fl.read(fl.LESSONS_FILE, "lessons")
    if not lessons:
        st.caption("None yet: lessons are proposed only for mistakes no check catches.")
    for x in lessons:
        st.markdown(f"**{x['id']}** ({x['status']}): {x['text']}")
        if x["status"] == "proposed":
            yes, no = st.columns(8)[:2]
            if yes.button("Approve", key=f"approve-{x['id']}"):
                fl.decide(x["id"], "approved")
                st.rerun()
            if no.button("Reject", key=f"reject-{x['id']}"):
                fl.decide(x["id"], "rejected")
                st.rerun()


def review_tab():
    st.caption("Every flagged sentence becomes a permanent test. If no check catches it, the LLM proposes "
               "one lesson, which reaches the report writer only if you approve it.")
    with st.expander("The current site report"):
        st.markdown(pdata.load("site_report"))
    flag_form()
    if st.button("Diagnose new feedback"):
        with st.spinner("Checking, and asking the LLM about anything no check catches..."):
            try:
                fl.review()
            except SystemExit as e:      # llm.py stops with a message when the key or the model fails
                st.error(str(e))
    feedback_table()
    lessons_list()
    change_log_table()


def change_log_table():
    """Every decision that changed how the project behaves, newest first (change_log.jsonl)."""
    st.subheader("Change log")
    rows = [{"when": e["time"], "what": e["kind"], "by": e["by"], "summary": e["summary"]}
            for e in reversed(change_log.entries())]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.caption("Nothing logged yet.")


# ============================================================================= VALIDATION
def nearby_runways(counts):
    """The fair score: real runways that meet the aircraft's slope limit, and how many the screen accepts."""
    tested, meets = counts["real_runways_tested"], counts["meet_the_slope_rule_on_bare_earth"]
    st.caption(f"The flatness rule, tested on {tested} real runways near {place.NAME}: the screen accepts "
               f"{counts['accepted']}. Many real runways are steeper than the WindRunner allows, so the fair "
               f"test is the {meets} that meet its limit on bare-earth data.")
    st.metric("Runways that meet the limit, accepted by the screen",
              f"{counts['accepted_of_those_that_meet_it']} of {meets}")


def validation_tab():
    numbers = ask_project.tool_validation()
    nearby_runways(numbers["nearby"])
    if not place.CENTER:
        limon_validation(numbers)
    with st.expander("The full validation report"):
        st.markdown(pdata.load("validation_report"))


def limon_validation(numbers):
    """What only Limon has: before and after the flatness fix, the picks re-measured, the held-out runways."""
    rows = [{"": label, "Before the fix": numbers["before"][key], "After": numbers["after"][key]}
            for label, key in [("Real runways accepted (terrain only)", "runways_accepted_terrain_only"),
                               ("Real runways accepted (all rules)", "runways_accepted_all_rules"),
                               ("Sites picked near Limon", "sites_picked"),
                               ("Picks as flat as a real runway", "picks_as_flat_as_a_real_runway")]]
    st.caption(f"{numbers['runways_tested']} real runways on the eastern Colorado plains, and every pick "
               "re-measured with USGS bare-earth heights.")
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    held = numbers["held_out"]
    if isinstance(held, dict):
        st.caption(f"Held-out check, on {held['runways_tested']} runways in western Kansas and Nebraska "
                   f"that the fix was never tuned on: {held['before_accepted_terrain_only']} accepted "
                   f"before the fix, {held['after_accepted_terrain_only']} after (terrain only).")


# ============================================================================= SCANS
SCAN_SAMPLE = os.path.join("examples", "central_us_sites.csv")
SCAN_COLUMNS = ["build_rank", "rank", "state", "problem_cost", "problems", "mean_slope_pct", "nearest_turbine_m", "lat", "lon"]


def scans_tab():
    files = sorted(glob.glob(os.path.join(scan_state.OUT_DIR, "*_sites.csv"))) or [SCAN_SAMPLE]
    path = st.selectbox("Scan", files, format_func=os.path.basename)
    sites = pd.read_csv(path)
    if "build_rank" not in sites:
        st.info("This scan was made before the checks ranked its sites; run scan_state.py again to rank them.")
        return
    shown = scan_filters(sites)
    st.caption(f"{len(shown)} of {len(sites)} sites. Checked sites are numbered by how hard their problems are "
               "to fix (build_rank, from problem_cost); the rest are in flatness order (rank).")
    st.map(shown, latitude="lat", longitude="lon", size=300)
    shown = shown.sort_values(["build_rank", "rank"])           # unchecked sites (no build_rank) last
    st.dataframe(shown[[c for c in SCAN_COLUMNS if c in shown]], hide_index=True)
    pick = st.selectbox("Every check of one site (by rank)", shown["rank"])
    if pick is not None:
        site = shown[shown["rank"] == pick].iloc[0].dropna()
        st.dataframe(site.astype(str).rename("value"))


def scan_filters(sites):
    """The sites the filters keep: chosen states, checked only, and without the chosen problems."""
    if "state" in sites:
        states = st.multiselect("States", sorted(sites["state"].unique()))
        sites = sites[sites["state"].isin(states)] if states else sites
    if st.checkbox("Only the checked sites", value=True):
        sites = sites[sites["build_rank"].notna()]
    hide = st.multiselect("Hide sites with these problems", list(scan_state.GOOD))
    for column in hide:
        sites = sites[~sites["problems"].fillna("").str.contains(column + ":")]
    return sites


def use_cloud_secret():
    """Streamlit Cloud keeps the LLM key in st.secrets, while llm.py reads it from the environment."""
    from streamlit.errors import StreamlitSecretNotFoundError
    try:
        os.environ.setdefault("NVIDIA_API_KEY", st.secrets["NVIDIA_API_KEY"])
    except (KeyError, StreamlitSecretNotFoundError):      # on a laptop: the key is in .env, or there's none
        pass


def main():
    st.set_page_config(page_title="WindRunner airstrip screen", layout="wide")
    use_cloud_secret()
    place_sidebar()
    st.title("WindRunner airstrip screen")
    st.caption(f"The area around {place.NAME}")
    tabs = st.tabs(["Screen", "Ask", "Review", "Validation", "Scans"])
    for tab, show in zip(tabs, [screen_tab, ask_tab, review_tab, validation_tab, scans_tab]):
        with tab:
            try:
                show()
            except FileNotFoundError as e:     # a step hasn't been run yet: say which, keep the other tabs
                st.info(str(e))


main()
