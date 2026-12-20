"""
Checks what a report says about GROUPS of sites, with the sites table. Two real mistakes led to this, and
neither was caught, because every number in them exists in the data:
  a count that doesn't match    "Six sites (ranks 4, 8, 14) are flagged as rough"     that's three ranks
  a claim about every site      "All sites passed the dry soil check"                 two were unsurveyed

site_report.wrong_comparisons() calls wrong_groups(), so the site report, the Ask agent, the feedback loop
and the evals all get this check.

It only judges wording it fully understands and skips the rest: "nearly all", "all other sites", "all sites
except...", "at least two". A false alarm costs a reader's trust in every other flag.
"""

import re

COUNTS = {word: n for n, word in enumerate(
    ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
     "thirteen", "fourteen", "fifteen"], start=1)}
COUNT = r"(?<![\w.,-])(?P<count>\d+|" + "|".join(COUNTS) + r")"
KIND = r"(?:(?:candidate|ranked|screened|identified|reported|selected)\s+)*"         # "15 ranked candidate sites"

# The verdicts a report can repeat, and the column each one comes from.
VERDICT_COLUMN = {"rough": "ground_check", "flat": "ground_check",
                  "dry": "soil_check", "wet": "soil_check", "unsurveyed": "soil_check"}
# The words that may stand between "sites" and the verdict, as in "are classified as having dry". Any
# other word ("are not dry", "are relatively flat") changes the meaning, so the claim is skipped.
LINKS = (r"(?:(?:is|are|was|were|has|have|had|having|exhibits?|shows?|sits?|lies?|pass(?:es|ed)?|flagged|rated|"
         r"classified|marked|checked|judged|found|to|be|as|by|on|with|the|a|an|usda|bare-earth|ground|soil|"
         r"checks?)\s+)+")
VERDICT = LINKS + r"[\"“'‘]?(?P<verdict>" + "|".join(VERDICT_COLUMN) + r")\b[\"”'’]?(?!\s+(?:enough|or)\b)"

RANK_LIST = r"ranks\s+(?P<ranks>\d+(?:(?:\s*(?:,\s*and|,|and|&|-|–|to|through)\s*)\d+)*)"
# "Six sites (ranks 4, 8, 14)" or "Six sites are flagged as rough (ranks 4, 8, 14)". The list must be closed
# by punctuation: in "(ranks 1 at 2,970 m, 4 at 4,924 m)" the numbers aren't all ranks.
LISTED_RE = re.compile(rf"{COUNT}\s+(?:of\s+(?:the\s+)?\d+\s+)?{KIND}sites\s*"
                       rf"(?:{LINKS}[\"“'‘]?\w+[\"”'’]?(?:\s+by\s+[\w\s-]+?)?\s*)?"
                       rf"[(\[—–,:]\s*{RANK_LIST}\s*[)\]—–.;]", re.I)
COUNTED_RE = re.compile(rf"{COUNT}\s+(?:of\s+(?:the\s+)?\d+\s+)?{KIND}sites?\s*(?:[(—–]\s*{RANK_LIST}\s*[)—–]\s*)?"
                        rf"{VERDICT}(?:\s+by\s+(?:the\s+)?ground[\s_]check)?\s*(?=[.,;(]|$)", re.I)
EVERY_RE = re.compile(rf"\b(?P<every>all|every|each|no|none)\s+(?:of\s+)?(?:the\s+)?(?:(?P<count>\d+|"
                      rf"{'|'.join(COUNTS)})\s+)?{KIND}sites?\s+{VERDICT}", re.I)

# "the flattest of the 15 sites (rank 1)": that 15 says which sites, not how many are in the list.
# "All four sites are flat" is a claim about every site, so wrong_every() judges it.
NOT_A_COUNT_RE = re.compile(r"\b(?:of|among|across|in|within|for|the|top|rank|ranks|least|most|than|about|nearly|"
                            r"other|another|all)\s+$", re.I)
HEDGED_RE = re.compile(r"\b(?:not|nearly|almost|if|whether|that)\s+$", re.I)
EXCEPT_RE = re.compile(r"\b(?:except|excluding|apart from|aside from|other than|besides|"
                       r"but (?:for )?(?:ranks?|sites?))\b", re.I)


def to_number(word):
    return int(word) if word.isdigit() else COUNTS[word.lower()]


def ranks_in(text):
    """"4, 8 and 14" -> {4, 8, 14}, and "1-5" -> {1, 2, 3, 4, 5}."""
    ranks = set()
    for first, last in re.findall(r"(\d+)(?:\s*(?:-|–|to|through)\s*(\d+))?", text):
        ranks.update(range(int(first), int(last or first) + 1))
    return ranks


def clause_end(sentence, m):
    """The sentence up to the end of the claim's own clause: what comes later can be about other sites."""
    stop = re.search(r"[,;]\s", sentence[m.end():])
    return sentence[:m.end() + stop.start()] if stop else sentence


def name_ranks(df):
    return "ranks " + ", ".join(str(r) for r in df["rank"]) if len(df) else "no site"


def wrong_lists(sentence):
    """Counts that disagree with the ranks listed right beside them."""
    bad = []
    for m in LISTED_RE.finditer(sentence):
        listed = len(ranks_in(m["ranks"]))
        if not NOT_A_COUNT_RE.search(sentence[:m.start()]) and to_number(m["count"]) != listed:
            bad.append((m.group(), f"it says {m['count']} but lists {listed}"))
    return bad


def wrong_counts(sentence, group_of):
    """Counts that disagree with the table: "six sites are flagged as rough" when three are."""
    bad = []
    for m in COUNTED_RE.finditer(sentence):
        group, verdict = group_of(clause_end(sentence, m)), m["verdict"].lower()
        column = VERDICT_COLUMN[verdict]
        if NOT_A_COUNT_RE.search(sentence[:m.start()]) or group is None or column not in group.columns:
            continue
        found = group[group[column] == verdict]
        if len(found) != to_number(m["count"]):
            bad.append((m.group(), f"{column} is {verdict} for {len(found)} ({name_ranks(found)})"))
    return bad


def wrong_every(sentence, group_of):
    """"All sites are dry" when one isn't, or "no sites are wet" when one is."""
    bad = []
    for m in EVERY_RE.finditer(sentence):
        group, verdict = group_of(clause_end(sentence, m)), m["verdict"].lower()
        column = VERDICT_COLUMN[verdict]
        hedged = HEDGED_RE.search(sentence[:m.start()]) or EXCEPT_RE.search(sentence)
        if hedged or group is None or column not in group.columns:
            continue
        if m["count"] and to_number(m["count"]) != len(group):       # "all four sites": which four isn't known
            continue
        none_claimed = m["every"].lower() in ("no", "none")
        against = group[(group[column] == verdict) == none_claimed]
        if len(against):
            is_or_not = "is" if none_claimed else "is not"
            bad.append((m.group(), f"{column} {is_or_not} {verdict} for {name_ranks(against)}"))
    return bad


def wrong_groups(sentence, group_of):
    """
    Every wrong claim about a group of sites in one sentence, as (part, why) pairs. group_of(text) gives the
    sites a text is about, or None if that's unclear (site_report.scope()).
    """
    listed = wrong_lists(sentence)
    # the same wrong count shouldn't be flagged twice, once by its list and once by the table
    counted = [] if listed else wrong_counts(sentence, group_of)
    return listed + counted + wrong_every(sentence, group_of)
