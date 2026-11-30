"""
Structured claims: the model states its comparisons as data first, the code checks each one exactly,
and the report is written from the true ones only.

WHY
  site_report.py's comparison check reads comparisons out of free text with patterns. Every new
  phrasing ("within the top five", "second-smallest", a non-breaking hyphen) needed a new pattern, and
  until it had one the check gave a false alarm or missed a mistake. A claim written as data, like
    {"kind": "extreme", "column": "end_to_end_grade_pct", "end": "low", "place": 2, "rank": 1,
     "among": [1, 2, 3, 4, 5]}
  needs no reading: its group, its place and its site are fields, and checking it is a few lines.

HOW
  1. One call: the model lists the comparisons the report should make, as JSON.
  2. The code checks each one against the table. False ones are left out, and listed under the report.
  3. The true ones, worded by the code, go to every section as the only comparisons allowed.
  The old comparison check still runs on the finished text: as a backstop, and as the eval's score.

LIMIT
  The prose can still make a comparison that isn't on the list. The backstop is there for that.

Run:
  python site_report.py --claims
"""

import json

import llm
import site_report as sr

KINDS = ("extreme", "compare", "range")
MAX_CLAIMS = 25
UNITS = (("_m3", " m3"), ("_pct", "%"), ("_m", " m"))     # "_m3" before "_m", so m3 isn't read as m

ASK = """
Before the report is written, list the comparisons it should make. Reply with ONLY a JSON array.
Each item is one of these:
  {"kind": "extreme", "column": C, "end": "low" or "high", "place": 1, "rank": R, "among": null}
      rank R has the lowest (or highest) value of C. "place": 2 means second lowest (or highest).
      "among": a list of ranks means "among those sites only"; null means among all sites.
  {"kind": "compare", "column": C, "rank": A, "relation": "lower" or "higher", "other_rank": B}
      rank A's value of C is lower (or higher) than rank B's.
  {"kind": "range", "column": C, "low": X, "high": Y, "among": null}
      C runs from X to Y, among all sites or only the listed ranks.
C is one of: COLUMNS.
List up to MAX claims an engineer would care about, especially about the top five sites and the
trade-offs between them.
"""


def ask_messages(df, settings, notes):
    """The site report's own rules and data, with the request for claims instead of a section."""
    user = sr.build_messages(df, settings, notes)[1]["content"]
    user = user.replace("Write the report now.", "List the claims now, as JSON.")
    ask = ASK.replace("COLUMNS", ", ".join(c for c in sr.RANKED_COLUMNS if c in df)).replace(
        "MAX", str(MAX_CLAIMS))
    return [{"role": "system", "content": sr.SYSTEM + ask}, {"role": "user", "content": user}]


def parse(text):
    """The JSON array in the model's reply (it sometimes wraps it in ```json fences), or [] if none."""
    start, end = text.find("["), text.rfind("]")
    try:
        claims = json.loads(text[start:end + 1])
    except ValueError:
        return []
    return [c for c in claims if isinstance(c, dict)][:MAX_CLAIMS] if isinstance(claims, list) else []


# ============================================================================= CHECKING
def fmt(value, col):
    unit = next((u for suffix, u in UNITS if col.endswith(suffix)), "")
    return f"{value:,g}{unit}"


def value_of(df, rank, col):
    rows = df.loc[df["rank"] == int(rank), col]
    if rows.empty:
        raise KeyError(f"there is no site ranked {rank}")
    return float(rows.iloc[0])


def group(df, among):
    return df if not among else df[df["rank"].isin([int(r) for r in among])]


def check_extreme(c, df):
    if c["end"] not in ("low", "high"):
        raise ValueError(f"end must be low or high, not {c['end']}")
    col, place = c["column"], int(c.get("place") or 1)
    g = group(df, c.get("among"))
    ordered = g.sort_values([col, "rank"], ascending=[c["end"] == "low", True])
    if not 1 <= place <= len(ordered):
        return False, f"that group has only {len(ordered)} sites"
    target = ordered[col].iloc[place - 1]
    value = value_of(df, c["rank"], col)              # first, so a rank that doesn't exist is unreadable
    holds = int(c["rank"]) in set(g["rank"]) and value == target                   # ties count
    return holds, f"rank {ordered['rank'].iloc[place - 1]} ({fmt(target, col)})"


def check_compare(c, df):
    if c["relation"] not in ("lower", "higher"):
        raise ValueError(f"relation must be lower or higher, not {c['relation']}")
    col = c["column"]
    a, b = value_of(df, c["rank"], col), value_of(df, c["other_rank"], col)
    holds = a < b if c["relation"] == "lower" else a > b
    return holds, f"rank {c['rank']} is {fmt(a, col)}, rank {c['other_rank']} is {fmt(b, col)}"


def check_range(c, df):
    values = group(df, c.get("among"))[c["column"]]
    low, high = values.min(), values.max()
    holds = sr.same_value(str(c["low"]), low) and sr.same_value(str(c["high"]), high)
    return holds, f"{fmt(low, c['column'])} to {fmt(high, c['column'])}"


CHECKS = {"extreme": check_extreme, "compare": check_compare, "range": check_range}


def check(claim, df):
    """(True/False, what the data says), or (None, why) for a claim the code can't read."""
    if claim.get("kind") not in KINDS or claim.get("column") not in sr.RANKED_COLUMNS:
        return None, "unknown kind or column"
    if claim["column"] not in df:
        return None, f"{claim['column']} isn't in this run's table"
    try:
        holds, why = CHECKS[claim["kind"]](claim, df)
        return bool(holds), why                         # a plain bool: numpy's True is not `True`
    except (KeyError, TypeError, ValueError) as e:      # a missing field, or a rank that doesn't exist
        return None, f"unreadable ({e})"


# ============================================================================= WORDING AND WRITING
def wording(c, df):
    """A true claim, worded by the code, so the writer gets the fact rather than a JSON object."""
    col = c["column"]
    what, low_word, high_word = sr.RANKED_COLUMNS[col]
    among = f"among ranks {', '.join(str(r) for r in c['among'])}, " if c.get("among") else ""
    if c["kind"] == "extreme":
        place = int(c.get("place") or 1)
        ordinal = "" if place == 1 else sr.ORDINAL_WORDS[place - 1] + " "
        word = low_word if c["end"] == "low" else high_word
        value = fmt(value_of(df, c["rank"], col), col)
        text = f"{among}rank {c['rank']} is the {ordinal}{word} ({what} {value})"
    elif c["kind"] == "compare":
        a, b = (fmt(value_of(df, c[k], col), col) for k in ("rank", "other_rank"))
        text = f"rank {c['rank']}'s {what} ({a}) is {c['relation']} than rank {c['other_rank']}'s ({b})"
    else:
        values = group(df, c.get("among"))[col]
        text = f"{among}{what} runs from {fmt(values.min(), col)} to {fmt(values.max(), col)}"
    return text[0].upper() + text[1:] + "."


def write_report(df, settings, notes, chat=llm.chat):
    """Claims first, checked by the code, then the sections written from the true ones."""
    claims = parse(chat(ask_messages(df, settings, notes), temperature=0.2))
    results = [(c, *check(c, df)) for c in claims]
    true_claims = "\n".join(f"- {wording(c, df)}" for c, holds, _ in results if holds)
    count = counts(results)
    print(f"  claims: {len(results)} proposed, {count['true']} true, {count['false']} false, "
          f"{count['unreadable']} unreadable")
    return sr.write_sections(df, settings, notes, chat=chat, checked_claims=true_claims), results


def counts(results):
    return {label: sum(h is value for _, h, _ in results)
            for label, value in (("true", True), ("false", False), ("unreadable", None))}


def claims_section(results):
    """The text under the report: how many claims were checked, and the false ones that were left out."""
    count = counts(results)
    lines = ["\n\n## Claims check",
             f"Before writing, the model stated {len(results)} comparisons as data and the code checked each "
             f"against the table: {count['true']} true (handed to the writer), {count['false']} false and "
             f"{count['unreadable']} unreadable (both left out)."]
    lines += [f"- `{json.dumps(c)}`: {'false; the data says ' if h is False else ''}{why}"
              for c, h, why in results if h is not True]
    return "\n".join(lines)
