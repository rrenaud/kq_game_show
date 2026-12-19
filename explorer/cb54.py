"""Add cb-54 (KQuity models/catboost_599) Gold odds for the Cab 4 games.

Events come from the same HiveMind partitions as kq45.py. Featurizing and
prediction run on prune, which holds the model, its berry_weights.json and
CatBoost 1.2.10 in ~/envs/kquity. Writes explorer/cb54.json.gz: one timeline
per game, in the same shape and video-second clock as model_timelines["ebm"].
"""

import gzip, json, shlex, subprocess
from pathlib import Path

import kq45

base = Path(__file__).resolve().parent
HOST = "prune"
PYTHON = "~/envs/kquity/bin/python"
KQUITY = "~/projects/KQuity"

# Runs on prune inside the KQuity checkout. Same replay as the EBM export:
# one state per event after five seconds, featurized before the event applies.
REMOTE = r"""
import datetime, gzip, json, sys
from export_predictions import _vectorize_game, _predict_and_assemble
from win_model import load_win_model
model = load_win_model('current_preferred_model.mdl')
assert model.berry_difficulty
payload = json.load(gzip.open(sys.stdin.buffer, 'rt'))
out = {}
for gid, evs in payload.items():
    raw = [(datetime.datetime.fromisoformat(s), k, v) for s, k, v in evs]
    vec = _vectorize_game(raw, False, berry_difficulty=True)
    pts, left = _predict_and_assemble(vec, model)
    out[gid] = dict(gold_on_left=left, pts=pts)
json.dump(out, sys.stdout)
"""

if __name__ == "__main__":
    data = json.load(gzip.open(base / "kq45.json.gz"))
    chapters = {str(c["game_id"]): c for c in data["chapters"]}
    payload = {
        g: [(s.isoformat(), k, v) for s, k, v in kq45.events[g]] for g in chapters
    }
    remote = f"cd {KQUITY} && {PYTHON} -c {shlex.quote(REMOTE)}"
    result = subprocess.run(
        ["ssh", HOST, remote],
        input=gzip.compress(json.dumps(payload).encode()),
        capture_output=True,
        check=True,
    )
    preds = json.loads(result.stdout)
    timelines = {}
    for g, ch in chapters.items():
        r = preds[g]
        assert r["gold_on_left"] == ch["gold_on_left"], g
        tl = [dict(t=round(p["t"] + ch["start_time"], 3), p=p["p"]) for p in r["pts"]]
        # Same replay as the EBM timeline, so the clocks must line up exactly.
        assert [p["t"] for p in tl] == [p["t"] for p in ch["model_timelines"]["ebm"]], g
        timelines[g] = tl
    with gzip.open(base / "cb54.json.gz", "wt") as f:
        json.dump(
            dict(
                video_id=data["video_id"],
                model="cb54: KQuity models/catboost_599 (54 berry features, P(blue))",
                timelines=timelines,
            ),
            f,
            separators=(",", ":"),
        )
    print(len(timelines), "games")
