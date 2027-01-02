"""How right a volleyball analysis is: its match.json compared with a sheet filled in by eye.

    python -m nitomatch.sports.volleyball.evaluate SHEET.yaml [SHEET.yaml ...] --data DIR

The options, the verdict and the tables are those of every sport: see `nitomatch/measuring.py`. Here are the sheet of
volleyball and what is counted.

A sheet (docs/volleyball.md, "Measuring a change"):

    analysis: cannes-toulon      # the folder of the match, in --data
    complete: true               # every point of the video is in it: a rally it does not have is a false one
    sets: [984]                  # when a new set starts, in seconds: the teams change ends
    points:                      # each with one time, in seconds of the video, and who won it, by any two names
      - {score: 130, winner: Toulon}               # when the score shown changes, a few seconds after the ball is down
      - {score: 153, winner: Toulon, late: true}   # put up late: the rally ended anywhere since the point before
      - {end: 181.5, winner: Cannes}               # when the ball is down, where no score is shown
      - {score: 212}                               # played, and nobody knows who won it

The app names the teams A and B, the sheet by the names it likes. Which is which is the way round that makes most winners
right, for the whole video: with few points this flatters, so compare two analyses rather than trust one figure.
"""

from __future__ import annotations

import ast
import hashlib
import sys
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from nitomatch import measuring
from nitomatch.measuring import Rate, pair

BEFORE_S, AFTER_S = 15.0, 4.0  # a rally gave a point when it ends this long before its score changes, or after
END_S = 4.0  # ... and this close to its end, when that is what the sheet gives
CUT_S = 3.0  # a rally that ends this near the end of the video may be cut by it: false only if it is no point
MOVED = 0.4 / 1280  # how far a ball may be off, in widths of the picture: a small part of a ball
TEAMS = "AB"

RATES = (
    Rate("found", "points found", "found", "points"),
    Rate("winner", "points given to the right team", "winner", "won"),
    Rate("false", "false rallies, of those shown", "false", "shown", more=False),
    Rate("cut", "points cut in several rallies, of those found", "cut", "whole", more=False),
    Rate("server", "serving team right", "server", "servers"),
    Rate("unwarned", "wrong team, of the points shown without a doubt", "unwarned", "no doubt", more=False),
    Rate("doubted", "shown as doubtful, of the points given to the right team", "doubted", "winner", more=False),
)


# --------------------------------------------------------------- the sheet
def _time(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load_sheet(path: Path) -> dict:
    """The sheet, checked: a typing error must not pass for a mistake of the analysis."""
    sheet = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(sheet, dict) or not sheet.get("analysis") or not isinstance(sheet.get("points"), list):
        raise ValueError(f"{path}: a sheet needs 'analysis' and 'points'")
    sets = sheet.setdefault("sets", [])
    if not isinstance(sets, list) or not all(_time(t) for t in sets):
        raise ValueError(f"{path}: 'sets' is a list of times in seconds")
    for p in sheet["points"]:
        if not isinstance(p, dict) or _time(p.get("score")) == _time(p.get("end")):
            raise ValueError(f"{path}: {p}: a point has one time in seconds, 'score' or 'end'")
        if p.keys() - {"score", "end", "winner", "late"}:
            raise ValueError(f"{path}: {p}: only 'score' or 'end', 'winner' and 'late' are read")
        if p.get("late") and "score" not in p:
            raise ValueError(f"{path}: {p}: only a score can be 'late'")
        if not isinstance(p.get("winner"), (str, type(None))):
            raise ValueError(f"{path}: {p}: 'winner' is the name of a team")
    sheet["points"].sort(key=_at)
    names = sorted({p["winner"] for p in sheet["points"] if p.get("winner")})
    if len(names) > 2:
        raise ValueError(f"{path}: more than two teams: {', '.join(names)}")
    return sheet


# --------------------------------------------------------------- what is counted
def _at(p: dict) -> float:
    return p["score"] if "score" in p else p["end"]


def _windows(points: list[dict]) -> list[tuple[float, float]]:
    """When the rally of each point may have ended."""
    out = []
    for i, p in enumerate(points):
        if "end" in p:
            out.append((p["end"] - END_S, p["end"] + END_S))
        else:
            since = p["score"] - BEFORE_S
            if p.get("late"):
                since = min(since, _at(points[i - 1])) if i else 0.0
            out.append((since, p["score"] + AFTER_S))
    return out


def _worth(p: dict, window: tuple[float, float], end: float) -> float:
    """1 for a rally that may have given a point, and a little more for the likeliest: of two, the later before a score,
    the nearer to an end."""
    if not window[0] <= end <= window[1]:
        return 0.0
    if "end" in p:
        return 1.01 - 0.01 * abs(end - p["end"]) / END_S
    return 1.0 + 0.01 * (end - window[0]) / (window[1] - window[0])


def _sides(points: list[dict], sets: list[float], found: list[tuple[int, dict]]) -> list[dict[str, str]]:
    """The letter of each team of the sheet, point by point: one way round for the video, kept or turned at every set
    (the letters may follow the players or the ends), the one that makes most winners right."""
    names = sorted({p["winner"] for p in points if p.get("winner")})
    names += [None] * (2 - len(names))
    ways = []
    for first in (0, 1):
        for turned in (0, 1) if sets else (0,):
            letters = [(first + turned * sum(_at(p) >= t for t in sets)) % 2 for p in points]
            ways.append([{names[0]: TEAMS[k], names[1]: TEAMS[1 - k]} for k in letters])
    return max(ways, key=lambda w: sum(w[i].get(points[i].get("winner")) == r["winner"] for i, r in found))


def compare(sheet: dict, match: dict) -> tuple[Counter, list[str]]:
    """What there is to count, and the mistakes one by one, in time order."""
    points, sets = sheet["points"], sheet["sets"]
    rallies = [e for e in match["events"] if e["type"] == "rally" and not e.get("ignored")]
    rallies.sort(key=lambda r: r["end_t"])
    n: Counter = Counter()
    wrong: list[tuple[float, str]] = []
    windows = _windows(points)
    pairs = dict(
        pair(len(points), len(rallies), lambda i, j: _worth(points[i], windows[i], rallies[j]["end_t"])),
    )
    sides = _sides(points, sets, [(i, rallies[j]) for i, j in pairs.items()])
    for i, p in enumerate(points):
        n["points"] += 1
        n["won"] += bool(p.get("winner"))
        if i not in pairs:
            wrong.append((_at(p), "point missed"))
            continue
        n["found"] += 1
        r = rallies[pairs[i]]
        name = {letter: team for team, letter in sides[i].items()}
        if p.get("winner"):
            right, sure = (
                name.get(r["winner"]) == p["winner"],
                bool(r.get("confident") or r.get("reviewed")),
            )  # as the app
            n["winner"] += right
            n["doubted"] += right and not sure
            n["no doubt"] += sure
            n["unwarned"] += sure and not right
            if not right:
                told = (
                    f"given to {name.get(r['winner']) or r['winner'] or 'nobody'}{', without a doubt' if sure else ''}"
                )
                wrong.append((_at(p), f"won by {p['winner']}, {told}"))
        # who wins a point serves the next one, but for the first of a set
        before = points[i - 1] if i and sheet.get("complete") else {}
        if before.get("winner") and not any(_at(before) < t <= _at(p) for t in sets):
            n["servers"] += 1
            right = name.get(r["serving"]) == before["winner"]
            n["server"] += right
            if not right:
                wrong.append((_at(p), f"served by {before['winner']}, given to {name.get(r['serving']) or 'nobody'}"))
    if sheet.get("complete"):
        _others(rallies, points, windows, pairs, match, n, wrong)
    return n, [f"{t:8.2f} s  {what}" for t, what in sorted(wrong)]


def _others(rallies, points, windows, pairs, match, n: Counter, wrong: list) -> None:
    """The rallies that gave no point: a piece of one that did, or a false one."""
    last = max((s["duration_s"] for s in match["match"]["sources"]), default=float("inf")) - CUT_S
    taken, cut = set(pairs.values()), set()
    for j, r in enumerate(rallies):
        if j in taken:
            n["shown"] += 1
            continue
        whose = next((i for i in pairs if windows[i][0] <= r["end_t"] <= windows[i][1]), None)
        if whose is not None:
            cut.add(whose)
        elif r["end_t"] < last:
            n["shown"] += 1
            n["false"] += 1
            wrong.append((r["t"], "not a point"))
    n["whole"], n["cut"] = n["found"], len(cut)
    wrong += [(_at(points[i]), "cut in several rallies") for i in cut]


# --------------------------------------------------------------- the analysis
def _mover(k: int):
    """The places of the ball, each moved by about what the network may be wrong by: one measure alone may be luck."""
    import numpy as np

    def move(found: dict, lab: dict | None) -> tuple[dict, dict | None]:
        rng = np.random.default_rng([k, 1])
        off = MOVED * found["meta"]["width"]

        def near(places):
            return places + rng.normal(0.0, off, places.shape)

        box = found["b_box"].astype(float)
        shift = near(np.zeros((len(box), 2)))
        found = {**found, "b_box": box + np.c_[shift, shift]}
        if "d_xy" in found:
            found["d_xy"] = near(found["d_xy"].astype(float))
        if lab is not None:
            ball = lab["ball"].copy()
            ball[:, :2] = near(ball[:, :2])
            lab = {**lab, "ball": ball}
        return found, lab

    return move


def reread(folder: Path, k: int = 0) -> dict:
    """What match.json would say with the code of today, from the detections kept in the folder, where nothing is
    written; for `k` above 0, with the ball moved by a little. The owner's corrections are left out: they would hide the
    mistakes."""
    from . import analyse, score

    if not (folder / analyse.DETECTIONS).is_file():
        raise ValueError(f"{folder}: no detections kept ({analyse.DETECTIONS}): analyse the video first")
    try:
        with redirect_stdout(sys.stderr):  # what the tracker says is not part of the figures (--json)
            got = analyse.read(folder, lambda *_: None, _mover(k) if k else None)
    except RuntimeError as e:
        raise ValueError(f"{folder}: {e}") from e
    finally:
        analyse._CACHE.clear()  # several matches are read, side by side: the memory of one is enough
    if got is None:
        raise ValueError(f"{folder}: no court marked")
    meta = got.found["meta"]
    score.count(got.events, (got.info.get("court") or {}).get("kind") or "indoor")
    seconds = len(got.found["frame"]) * meta["stride"] / float(meta["fps"])
    return {"events": got.events, "match": {"sources": [{"duration_s": seconds}]}}


def detection_code() -> str:
    """A mark of the code that finds the ball and the players: `reread` does not run it, so a change there must be told."""
    import nitobad

    here, shared = Path(__file__).parent, Path(nitobad.__file__).parent
    code = [
        ast.dump(ast.parse(p.read_text(encoding="utf-8")))
        for p in (here / "detect.py", here / "motion.py", shared / "shuttle.py")
    ]
    tree = ast.parse((here / "bokc.py").read_text(encoding="utf-8"))
    code.append(next(ast.dump(f) for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "read"))
    return hashlib.sha256("\n".join(code).encode()).hexdigest()[:12]


SPORT = measuring.Sport("volleyball/matches", RATES, load_sheet, compare, reread, detection_code=detection_code)

if __name__ == "__main__":
    sys.exit(measuring.main(SPORT))
