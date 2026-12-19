"""Build the Cab 4 candidate data from local HiveMind partitions and KQuity."""

import csv, gzip, json, sys, datetime as dt
from pathlib import Path
from collections import defaultdict

root = Path.home()
high = root / "kq_stream_highlights"
kq = root / "KQuity"
sys.path[:0] = [str(high), str(kq)]
import audio_align as a

video = "c4HG3NDgD1Y"
db = kq / "unfiltered_partitioned"
matches = {
    str(m["id"]): m
    for m in json.load(open(high / "cache/hivemind/matches_by_tournament/692.json"))
    if m["bracket"] == 1245
}
games = {
    g["id"]: g
    for g in csv.DictReader(open(db / "game.csv"))
    if g["tournament_match_id"] in matches
}
events = defaultdict(list)
for _, stamp, typ, values, gid in csv.reader(
    gzip.open(db / "gameevents_805.csv.gz", "rt")
):
    if gid in games:
        events[gid].append((dt.datetime.fromisoformat(stamp), typ, values))


def start(gid):
    return next(t for t, k, v in events[gid] if k == "gamestart")


def pulses(gid):
    s = start(gid)
    return [
        ((t - s).total_seconds() + a.SOUND_TYPES[k][1], a.SOUND_TYPES[k][0])
        for t, k, v in events[gid]
        if k in a.SOUND_TYPES
    ]


cab = sorted(
    g
    for g in events
    if games[g]["cabinet_name"] == "kq404"
    and any(k == "gamestart" for t, k, v in events[g])
)
origin = dt.datetime.fromisoformat("2025-06-29T17:32:36+00:00")


maps = json.load(open(kq / "map_structure_info.json"))


def add_queen_windows(ch):
    # Use actual kill timestamps. Egg features are pre-event and may update much later.
    gid = str(ch["game_id"])
    zero = start(gid)
    windows = []
    for stamp, kind, raw in events[gid]:
        if kind != "playerKill":
            continue
        values = raw.strip("{}").split(",")
        if values[4] != "Queen":
            continue
        death = round(ch["start_time"] + (stamp - zero).total_seconds(), 3)
        windows.append(
            dict(
                team="blue" if values[3] == "2" else "gold",
                death=death,
                first=round(death - 0.1, 3),
                last=round(death + 6.5, 3),
            )
        )
    ch["queen_windows"] = windows


def add_famine(ch):
    # At Cab 4 the next pickup follows depletion by 90–93 seconds.
    gid = str(ch["game_id"])
    supply = maps[games[gid]["map_name"]]["total_berries"]
    spent = 0
    windows = []
    origin = start(gid)
    for stamp, kind, _ in events[gid]:
        if kind not in ("berryDeposit", "berryKickIn", "useMaiden"):
            continue
        spent += 1
        if spent == supply:
            t = round(ch["start_time"] + (stamp - origin).total_seconds(), 3)
            windows.append([t, round(t + 90, 3)])
            spent = 0
    ch["famine_windows"] = windows


def add_set_info(ch):
    match = matches[games[str(ch["game_id"])]["tournament_match_id"]]
    ch["match_id"] = match["id"]
    ch["both_won"] = min(match["blue_score"], match["gold_score"]) > 0


def write(chapters):
    if len(chapters) != 52:
        raise ValueError("Expected 52 Cab 4 games")
    cache = a.FEAT_DIR / f"{video}.mel.npy"
    if not cache.exists():
        a.compute_features(root / f"Videos/kq/Cab4 DoubleElim [{video}].mp4", cache)
    env = a.onset_envelope(a.load_mel(video))
    for ch in chapters:
        add_set_info(ch)
        g = str(ch["game_id"])
        off, z, _, z2 = a.peak_stats(
            *a.offset_scores(env, pulses(g), ch["start_time"], 60)
        )
        if abs(off + 0.9) > 0.15 or z < 6:
            raise ValueError(f"Check audio match {g}: {off}, {z}")
        ch["audio_shift"] = round(float(off), 3)
        ch["audio_z"] = round(float(z), 2)
        ch["start_time"] = round(ch["start_time"] + ch["audio_shift"], 3)
        add_famine(ch)
        add_queen_windows(ch)
        ch["end_time"] = round(ch["start_time"] + ch["duration"], 3)
        for pt in ch["model_timelines"]["ebm"]:
            pt["t"] = round(pt["t"] + ch["start_time"], 3)
    with gzip.open(Path(__file__).with_name("kq45.json.gz"), "wt") as f:
        json.dump(dict(video_id=video, chapters=chapters), f, separators=(",", ":"))


if __name__ == "__main__":
    from export_predictions import _vectorize_game, _predict_and_assemble
    from ebm_model import load_win_model

    model = load_win_model(str(kq / "model_experiments/ebm/ebm_qf_12m.ebm.pkl"))
    chapters = []
    for g in cab:
        print(g, start(g), flush=True)
        vec = _vectorize_game(events[g], True)
        if not vec:
            continue
        pts, left = _predict_and_assemble(vec, model, "groups")
        clean = [
            {
                k: v
                for k, v in p.items()
                if k in ("t", "p", "sx", "sv", "sr", "ee", "bc", "pw", "x")
            }
            for p in pts
        ]
        chapters.append(
            dict(
                game_id=int(g),
                map=games[g]["map_name"][4:].title(),
                gold_on_left=left,
                start_time=(start(g) - origin).total_seconds(),
                duration=(
                    dt.datetime.fromisoformat(games[g]["end_time"]) - start(g)
                ).total_seconds(),
                model_timelines={"ebm": clean},
            )
        )

    write(chapters)
