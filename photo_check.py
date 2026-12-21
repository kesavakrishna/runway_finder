"""
Photo check: an AI model looks at each site's aerial photo for things no map in this project shows.
(Run order: after soil.py. Needs the internet and NVIDIA_API_KEY the first time.)

WHY
  The screen reads height, land cover and soil maps at 30 m. None of them shows a gravel road, a fence or a
  gully a few meters wide, so a "flat and dry" site can still have a highway across it (site 11 near Limon
  does). aerial.py shows a person the photo; this reads all of them and says which ones to open first.

WHAT IT DOES
  Each strip is cut into 3 close-up photos, turned so the runway runs left to right with its edges drawn.
  The model answers yes or no for each thing in THINGS. The code checks the reply's shape, asks again if it
  is wrong, and decides the verdict. It adds two columns to windrunner_candidates.csv:
    photo_finds   what was seen, e.g. "channel, road"
    photo_check   "look closer" (a road, channel or building), "nothing seen", or "no data"
  A field boundary is listed but doesn't change the verdict: most strips here cross one, and a fence can be
  moved. Like the ground and soil checks, it flags sites and never deletes them.

HOW GOOD IS IT?  Not good enough yet, which is why run_all.py doesn't run it.
  python photo_check.py --score   compares the answers with labels made by eye (photo_labels.json).
  Qwen2.5-VL 7B, run on a laptop graphics card (RTX 4060, about 50 s a photo), on the 45 Limon photos:
    road 6 of 12 found, field boundary 5 of 32, channel 0 of 5, building 1 of 2; no false alarms at all.
  So it's right when it says yes, but it misses half the roads and every gully: it called site 7, with a
  creek and a road junction on it, clean. "Nothing seen" is not "nothing there". (NVIDIA's model couldn't
  be scored on 2026-12-20: its safety screening was down. Try it again with --score.)
  The labels were made by Claude, by eye, before seeing any answer; a person hasn't checked them yet.

A SIMPLER CHECK THAT WORKS BETTER: line_check(), no model at all
  A track, ditch or fence line shows up as a narrow band, lighter or darker than the ground on both sides,
  running all the way across the strip. line_score() looks for that band at every angle up to 60 degrees off
  straight across. On the same 45 photos: road 11 of 12 found, 4 false alarms in 24 (mostly field edges, which
  often carry a fence). It's what scan_state.py --photos uses. Half a second a photo, and nothing to install.

WHICH MODEL
  By default an NVIDIA model, with NVIDIA_API_KEY. To run a free model on this computer instead, install
  Ollama (ollama.com), download a model that reads images, and name it in PHOTO_MODEL_LOCAL:
    ollama pull qwen2.5vl:7b
    PHOTO_MODEL_LOCAL=qwen2.5vl:7b python photo_check.py
  Nothing leaves the computer then. Each model's answers are cached and scored separately.

Data: USDA NAIP aerial photos, 0.3-0.6 m, public domain.
Run:
  python photo_check.py
"""

import base64
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage

import aerial
import llm
import place
import windrunner_strip_finder as w
from ground_check import CANDIDATES

LOCAL_MODEL = os.environ.get("PHOTO_MODEL_LOCAL")          # e.g. qwen2.5vl:7b, run by Ollama
LOCAL_SERVER = "http://localhost:11434/v1"                   # Ollama's usual address
VISION_MODEL = LOCAL_MODEL or os.environ.get("NIM_VISION_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
SECTIONS = 3                 # a strip is read in pieces, so a fence is a few pixels wide instead of none
HALF_VIEW_M = 110            # how far each side of the centerline a section shows (the strip itself is 45 m)
PIXEL_M = 0.6                # about NAIP's own detail
EDGE_COLOR = (0, 255, 255)
AT_ONCE = 4                  # photos downloaded, or questions asked, at the same time
TRIES = 2                    # ask again once if the reply isn't the JSON asked for

# What to look for, in the words the model reads.
THINGS = {
    "road": "a paved or gravel road, or a worn dirt vehicle track, between the cyan lines",
    "field_boundary": "a fence line, hedge or straight edge between two fields or pastures, between the cyan lines",
    "channel": "a gully, creek bed, ditch or eroded drainage channel, between the cyan lines",
    "building": "a house, barn, shed or other structure, anywhere in the photo",
}
SERIOUS = ("road", "channel", "building")
LABELS_FILE = "photo_labels.json"

LINE_ANGLES_DEG = np.arange(-60, 61, 5)    # from straight across the strip
LINE_FLANK_PX = 10          # a track or ditch is 3-6 m wide, so its sides are looked at 6 m out
LINE_FOUND = 14             # the score that found 11 of 12 labelled roads with 4 false alarms in 24
LINE_BLUR_PX = (2, 8)       # smooths away plough furrows, then removes slow changes in brightness

PROMPT = """This aerial photo shows farmland or grassland from straight above, about 610 m wide. The two
horizontal cyan lines are drawn on the photo: they mark the edges of a planned 90 m wide runway.

For each thing below, say whether the photo shows it. Parallel stripes inside one field are crop rows or
tractor marks, not roads or boundaries. If you can't tell, answer "no".
{things}

Reply with ONLY this JSON:
{{{shape}}}""".format(things="\n".join(f"- {name}: {what}" for name, what in THINGS.items()),
                    shape=", ".join(f'"{name}": "yes" or "no"' for name in THINGS))


# ============================================================================= THE CLOSE-UP PHOTOS
def section_photos(x, y, angle_deg, length_m):
    """Paths of the strip's close-up photos, end to end, each turned so the runway runs left to right."""
    stem = f"strip_{round(x)}_{round(y)}_{round(angle_deg)}_{round(length_m)}"
    folder = place.path(aerial.CACHE_DIR)
    paths = [os.path.join(folder, f"{stem}_{i + 1}.jpg") for i in range(SECTIONS)]
    if not all(os.path.exists(p) for p in paths):
        from PIL import Image
        strip = straighten(x, y, angle_deg, length_m)
        os.makedirs(folder, exist_ok=True)
        for path, section in zip(paths, np.array_split(strip, SECTIONS, axis=1)):
            Image.fromarray(section).save(path, quality=92)
    return paths


def straighten(x, y, angle_deg, length_m):
    """The photo along the strip, with the strip's two edges drawn: rows go across it, columns along it."""
    from pyproj import Transformer
    image, (left, right, bottom, top), crs, _ = aerial.download(x, y, length_m, margin_m=2 * HALF_VIEW_M, level=0)
    _, _, u = w.runway_ends(x, y, angle_deg, length_m)
    along = np.arange(-length_m / 2, length_m / 2, PIXEL_M)
    across = np.arange(HALF_VIEW_M, -HALF_VIEW_M, -PIXEL_M)[:, None]
    # u points along the runway and (-u[1], u[0]) to its left, so this walks the strip in map coordinates
    east, north = x + along * u[0] - across * u[1], y + along * u[1] + across * u[0]
    px, py = Transformer.from_crs(place.UTM_CRS, crs, always_xy=True).transform(east, north)
    rows, cols = image.shape[:2]
    col = np.clip(np.round((px - left) / (right - left) * (cols - 1)).astype(int), 0, cols - 1)
    row = np.clip(np.round((top - py) / (top - bottom) * (rows - 1)).astype(int), 0, rows - 1)
    strip = image[row, col].astype("uint8")
    on_edge = np.abs(np.abs(across[:, 0]) - w.STRIP_WIDTH_M / 2) < PIXEL_M
    strip[on_edge] = EDGE_COLOR
    return strip


# ============================================================================= ASKING THE MODEL
def local_chat(messages, model, temperature):
    """llm.chat's job, for a model Ollama runs on this computer (it speaks the same language as NVIDIA's)."""
    from openai import OpenAI
    client = OpenAI(base_url=LOCAL_SERVER, api_key="not needed")
    reply = client.chat.completions.create(model=model, messages=messages, temperature=temperature)
    return reply.choices[0].message.content or ""


def read_reply(text):
    """The model's answers as {thing: True or False}, or None unless every thing got a plain yes or no."""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group()) if m else {}
    except json.JSONDecodeError:
        return None
    answers = {name: str(data.get(name)).strip().lower() for name in THINGS}
    if any(a not in ("yes", "no") for a in answers.values()):
        return None
    return {name: a == "yes" for name, a in answers.items()}


def look(path, chat=None):
    """What the model sees in one photo, cached beside it. None if it can't be asked or gives no usable reply."""
    from openai import APIError
    asked = hashlib.sha256((VISION_MODEL + PROMPT).encode()).hexdigest()[:8]     # a new prompt asks again
    saved = path.replace(".jpg", f"_{asked}.json")
    if os.path.exists(saved):
        with open(saved) as f:
            return json.load(f)
    with open(path, "rb") as f:
        photo = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
    question = [{"role": "user", "content": [{"type": "text", "text": PROMPT},
                                             {"type": "image_url", "image_url": {"url": photo}}]}]
    chat = chat or (local_chat if LOCAL_MODEL else llm.chat)
    for _ in range(TRIES):
        try:
            answers = read_reply(chat(question, model=VISION_MODEL, temperature=0))
        except APIError as e:                    # the service is down: this photo is "no data", not a crash
            print(f"  {os.path.basename(path)}: {e}")
            return None
        if answers:
            with open(saved, "w") as f:
                json.dump(answers, f)
            return answers
    return None


# ============================================================================= LINES ACROSS THE STRIP
def line_score(path):
    """How clearly a narrow line (a track, ditch or fence line) runs all the way across the strip in one photo."""
    from PIL import Image
    gray = np.asarray(Image.open(path).convert("L"), float)
    detail = ndimage.gaussian_filter(gray, LINE_BLUR_PX[0]) - ndimage.gaussian_filter(gray, LINE_BLUR_PX[1])
    mid = gray.shape[0] // 2
    half = int(w.STRIP_WIDTH_M / 2 / PIXEL_M) - 4              # rows inside the drawn edges
    rows = np.arange(mid - half, mid + half)
    starts = np.arange(0, gray.shape[1], 2)
    best = 0.0
    for angle in np.radians(LINE_ANGLES_DEG):
        cols = starts[:, None] + (rows - mid) * np.tan(angle)  # one candidate line per row of this array
        on_photo = (cols.min(axis=1) >= 0) & (cols.max(axis=1) < gray.shape[1])
        if not on_photo.any():
            continue
        r = np.broadcast_to(rows, cols.shape)
        at = lambda shift: ndimage.map_coordinates(detail, [r, cols + shift], order=1, mode="nearest")
        side = LINE_FLANK_PX / np.cos(angle)
        center, left, right = at(0), at(-side), at(side)
        for sign in (1, -1):                                   # lighter (gravel) or darker (a wet ditch)
            stands_out = np.minimum(sign * (center - left), sign * (center - right))
            # the median along the line: a line must stand out most of the way across, not in one spot
            best = max(best, np.median(stands_out, axis=1)[on_photo].max())
    return best


def line_check(sites):
    """{"photo_check": "line across the strip" or "nothing seen"} for every site, from its section photos."""
    found = []
    for s in sites:
        paths = section_photos(s["x"], s["y"], s["angle_deg"], s["strip_length_m"])
        crossed = any(line_score(p) >= LINE_FOUND for p in paths)
        found.append({"photo_check": "line across the strip" if crossed else "nothing seen"})
    return found


# ============================================================================= THE VERDICT
def summarize(sections):
    """The two columns for one site, from its sections' answers. The code decides; the model only looks."""
    if not sections or any(s is None for s in sections):
        return {"photo_finds": None, "photo_check": "no data"}
    finds = [name for name in THINGS if any(s[name] for s in sections)]
    serious = any(name in SERIOUS for name in finds)
    return {"photo_finds": ", ".join(finds) or "nothing", "photo_check": "look closer" if serious else "nothing seen"}


def check_sites(sites):
    """The photo_finds and photo_check of every site (a list of dicts with x, y, angle_deg, strip_length_m)."""
    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        photos = list(pool.map(lambda s: section_photos(s["x"], s["y"], s["angle_deg"], s["strip_length_m"]), sites))
        answers = list(pool.map(look, [p for paths in photos for p in paths]))
    return [summarize(answers[i * SECTIONS:(i + 1) * SECTIONS]) for i in range(len(sites))]


# ============================================================================= HOW GOOD IS IT?
def score(labels, answers):
    """
    Per thing: how many of the labelled ones were found, and how many false alarms, as
    {thing: {"there", "found", "not_there", "false_alarms"}}. Labels marked "unsure" are left out.
    """
    result = {}
    for name in THINGS:
        pairs = [(label[name], answers[photo][name]) for photo, label in labels.items()
                 if answers.get(photo) and label[name] != "unsure"]
        there = [seen for real, seen in pairs if real == "yes"]
        not_there = [seen for real, seen in pairs if real == "no"]
        result[name] = {"there": len(there), "found": sum(there),
                        "not_there": len(not_there), "false_alarms": sum(not_there)}
    return result


def score_main():
    with open(LABELS_FILE, encoding="utf-8") as f:
        labels = json.load(f)["photos"]
    paths = [os.path.join(aerial.CACHE_DIR, photo + ".jpg") for photo in labels]
    # The line check first: it takes seconds, while a model on a laptop takes about a minute a photo.
    lines = {photo: line_score(path) >= LINE_FOUND for photo, path in zip(labels, paths)}
    roads = [(label["road"], lines[photo]) for photo, label in labels.items() if label["road"] != "unsure"]
    print(f"line_check (no model): road found {sum(seen for real, seen in roads if real == 'yes')} of "
          f"{sum(real == 'yes' for real, _ in roads)}; false alarms "
          f"{sum(seen for real, seen in roads if real == 'no')} of {sum(real == 'no' for real, _ in roads)}",
          flush=True)
    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        answers = dict(zip(labels, pool.map(look, paths)))
    print(f"{VISION_MODEL} on {len(labels)} labelled photos ({sum(a is None for a in answers.values())} unread)")
    for name, s in score(labels, answers).items():
        print(f"  {name:15} found {s['found']} of {s['there']}; "
              f"false alarms {s['false_alarms']} of {s['not_there']}")


def main():
    import pandas as pd
    csv = place.path(CANDIDATES)
    df = pd.read_csv(csv)
    found = pd.DataFrame(check_sites(df.to_dict("records")), index=df.index)
    df[found.columns] = found
    df.to_csv(csv, index=False)
    print(df[["rank", "photo_finds", "photo_check"]].to_string(index=False))
    print(f"Photo check of {len(df)} sites: {df['photo_check'].value_counts().to_dict()}. Saved {csv}")


if __name__ == "__main__":
    score_main() if "--score" in sys.argv else main()
