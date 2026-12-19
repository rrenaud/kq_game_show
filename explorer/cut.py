"""Build one keyframe-aligned reel and a private round manifest from the ratings."""

import csv, sqlite3, gzip, json, subprocess, tempfile, hashlib
from pathlib import Path
from collections import defaultdict

base = Path(__file__).resolve().parent
root = base.parent
source = Path.home() / "Videos/kq/Cab4 DoubleElim [c4HG3NDgD1Y] gameplay.mp4"
data = json.load(gzip.open(base / "kq45.json.gz"))
chapters = {c["game_id"]: c for c in data["chapters"]}
# Gold odds come from cb-54 (KQuity models/catboost_599), built by cb54.py.
# EBM odds stay alongside for comparison.
MODEL = "cb54"
cb54 = json.load(gzip.open(base / "cb54.json.gz"))
assert cb54["video_id"] == data["video_id"]
timelines = {
    m: (
        {gid: c["model_timelines"]["ebm"] for gid, c in chapters.items()}
        if m == "ebm"
        else {int(g): tl for g, tl in cb54["timelines"].items()}
    )
    for m in ("ebm", MODEL)
}


def gold_at(model, gid, t):
    # Last state at or before the freeze; p is P(blue wins).
    p = next(pt for pt in reversed(timelines[model][gid]) if pt["t"] <= t)
    return round(100 * (1 - p["p"]))


outcomes = {
    int(r["id"]): r
    for r in csv.DictReader(
        open(Path.home() / "KQuity/unfiltered_partitioned/game.csv")
    )
    if int(r["id"]) in chapters
}
# Manually checked at the final encoded frame. Keep the rating tied to its original event.
freeze_overrides = {
    "c4HG3NDgD1Y/1581598/6046.653": 6038.8,
    # The original freeze was mid-famine. This is the most two-sided famine-free
    # moment (Gold 40%), ten seconds after berries respawn.
    "c4HG3NDgD1Y/1581930/18849.664": 18883.204,
}
grouped = defaultdict(list)
for key, stars in sqlite3.connect(base / "ratings.sqlite").execute(
    "SELECT candidate,stars FROM ratings WHERE stars>=4 ORDER BY candidate"
):
    video, gid, t = key.split("/")
    assert video == data["video_id"], key
    gid = int(gid)
    t = freeze_overrides.get(key, float(t))
    c = chapters[gid]
    # The famine countdown banner would read backwards in the mirrored reel.
    if any(a < t and t - 4 < b for a, b in c["famine_windows"]):
        print(f"skipping {key}: clip overlaps a berry famine")
        continue
    if any(w["first"] <= t < w["last"] for w in c["queen_windows"]):
        raise ValueError(
            f"{key}: possible queen blink. Review the footage and set a clear freeze override."
        )
    grouped[gid].append(
        dict(
            game=gid,
            t=t,
            stars=stars,
            gold=gold_at(MODEL, gid, t),
            map=c["map"],
            ebm=gold_at("ebm", gid, t),
        )
    )
# Ties favor the closer prediction. Put alternate cuts at the end of the reel.
# The tie-break stays on EBM odds, which chose the uploaded reel's order, so
# changing models never reorders footage.
for picks in grouped.values():
    picks.sort(key=lambda p: (-p["stars"], abs(50 - p["ebm"])))
primary = [v[0] for v in grouped.values()]
cuts = primary + [p for v in grouped.values() for p in v[1:]]
for i, p in enumerate(cuts):
    p["start"] = i * 5
# The reel name depends only on the footage, so new odds reuse the encoded and
# uploaded reel. Reels encoded before this naming keep their original names.
footage = [[p["game"], p["t"], p["start"]] for p in cuts]
version = hashlib.sha256(json.dumps(footage).encode()).hexdigest()[:8]
legacy_names = {"8f3aa52a": "reel-fe1dd42d"}
name = legacy_names.get(version, f"reel-{version}")
# Mirrored so players are less likely to recognize broadcast footage. Team
# colors are unchanged, so the answers still hold.
media = root / "public/clips" / f"{name}-mirror.mp4"
media.parent.mkdir(exist_ok=True)


def run(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-v", "error", *map(str, args)], check=True
    )


def encode():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for i, p in enumerate(cuts):
            print(i + 1, p, flush=True)
            # Four seconds of gameplay, then hold the last frame for safe browser pausing.
            run(
                "-ss",
                p["t"] - 4,
                "-i",
                source,
                "-t",
                5,
                "-vf",
                "fps=60,trim=end_frame=240,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=60,scale=1280:720,hflip",
                "-af",
                "atrim=end=4,asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st=3.94:d=0.06,apad=whole_dur=5",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                20,
                "-maxrate",
                "2800k",
                "-bufsize",
                "2400k",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "pcm_s16le",
                folder / f"{i}.mkv",
            )
        listing = folder / "list"
        listing.write_text(
            "".join(f"file {i}.mkv\nduration 5\n" for i in range(len(cuts)))
        )
        run(
            "-f",
            "concat",
            "-i",
            listing,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "112k",
            "-movflags",
            "+faststart",
            folder / "out.mp4",
        )
        assert (folder / "out.mp4").stat().st_size < 25 * 1024**2
        media.write_bytes((folder / "out.mp4").read_bytes())


if media.exists():
    print("keeping", media)
else:
    encode()
# After uploading the reel unlisted, map its name to the video ID here so the
# game streams from YouTube instead of the bundled MP4.
uploads = base / "youtube.json"
youtube = json.loads(uploads.read_text()).get(name) if uploads.exists() else None
clip = f"https://youtu.be/{youtube}" if youtube else "/clips/" + media.name
# Play order can differ from reel order. Games listed here are played last.
play_last = [1581725]
order = sorted(primary, key=lambda p: p["game"] in play_last)


TRACK = {"Day": (110, 1810), "Dusk": (110, 1810), "Twilight": (110, 1810), "Night": (210, 1710)}


def state_at(gid, t):
    """Logged game state at the freeze, oriented like the mirrored reel."""
    c = chapters[gid]
    pt = next(q for q in reversed(c["model_timelines"]["ebm"]) if q["t"] <= t)
    # Workers by pattern: Stripes, Abs, Skulls, Checks. Bits: 1 speed, 2 warrior, 4 berry.
    workers = lambda team: [
        dict(speed=bool(code & 1), warrior=bool(code & 2), berry=bool(code & 4))
        for code in pt["pw"][team]
    ]
    snail = None
    if pt.get("sx") is not None:
        # Snail track ends in screen pixels (kq_stream_highlights MAP_STRUCTURE).
        left, right = TRACK[c["map"]]
        if not c["gold_on_left"]:
            left, right = 1920 - right, 1920 - left
        x = pt["sx"] + pt.get("sv", 0) * (t - pt["t"])
        # The reel is mirrored, so measure from the right edge of the original.
        frac = min(1, max(0, (right - x) / (right - left)))
        # It faces the way it last moved; mirroring reverses that.
        last_v = next(
            (q["sv"] for q in reversed(c["model_timelines"]["ebm"]) if q["t"] <= t and q.get("sv")),
            0,
        )
        rider = None
        if pt.get("sr"):
            sr = pt["sr"]
            team = 0 if sr % 2 == 0 else 1
            rider = dict(
                team="blue" if team == 0 else "gold",
                char=["stripes", "abs", "skulls", "checks"][(sr - 3) >> 1],
                speed=bool(pt["pw"][team][(sr - 3) >> 1] & 1),
            )
        snail = dict(at=round(frac, 3), facing="left" if last_v >= 0 else "right", rider=rider)
    # Arrays are [blue, gold].
    return dict(
        eggs=dict(blue=pt["ee"][0], gold=pt["ee"][1]),
        berries=dict(blue=pt["bc"][0], gold=pt["bc"][1]),
        workers=dict(blue=workers(0), gold=workers(1)),
        snail=snail,
        famine=any(a <= t < b for a, b in c["famine_windows"]),
        gold_left=not c["gold_on_left"],
    )


rounds = []
for p in order:
    g = p["game"]
    r = outcomes[g]
    rounds.append(
        dict(
            # Picks are keyed by this id, so reordering keeps players' answers.
            id=g,
            clip=clip,
            # Served from our own site if YouTube can't play part of the reel.
            fallback="/clips/" + media.name,
            start=p["start"],
            gold=p["gold"],
            map=p["map"],
            state=state_at(g, p["t"]),
            winner=r["winning_team"],
            finish=r["win_condition"].title(),
            extras=[
                dict(start=a["start"], gold=a["gold"], state=state_at(g, a["t"]))
                for a in grouped[g][1:]
            ],
        )
    )
(root / "rounds.json").write_text(
    json.dumps(dict(season=f"{name}-{MODEL}", title="Round", rounds=rounds), indent=2)
    + "\n"
)
with open(base / "cut-list.csv", "w") as f:
    writer = csv.DictWriter(f, fieldnames=cuts[0].keys())
    writer.writeheader()
    writer.writerows(cuts)
print(media)
