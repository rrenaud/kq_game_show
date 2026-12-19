"""Enrich the local explorer only. Never include spoilers in public game assets."""

import csv, json, math, gzip
from pathlib import Path
import pandas as pd
from kq45 import root, kq, high, events, games, start, video

ts = root / "KQTrueSkill"
ratings = pd.read_parquet(
    kq / "player_ratings/pregame_ratings_prod_all.parquet"
).set_index("game_id")
history = json.load(open(ts / "results/performance.json"))["players"]
names = {
    int(r["id"]): r["name"]
    for r in csv.DictReader(open(ts / "data/corpus/players.csv"))
}
seats = {
    (int(g), int(p)): int(u)
    for g, p, u in pd.read_parquet(
        ts / "data/game_stats/seats", columns=["game_id", "position", "user_id"]
    ).itertuples(index=False, name=None)
    if u > 0
}
for row in csv.DictReader(open(kq / "unfiltered_partitioned/usergame.csv")):
    if row["game_id"] in events and row["user_id"]:
        seats[int(row["game_id"]), int(row["position_id"])] = int(row["user_id"])


def finish(c):
    gid = c["game_id"]
    g = str(gid)
    info = games[g]
    kind = info["win_condition"]
    side = info["winning_team"]
    for stamp, event, raw in reversed(events[g]):
        vals = raw.strip("{}").split(",")
        if kind == "military" and event == "playerKill" and vals[4] == "Queen":
            pid = int(vals[2])
        elif kind == "economic" and event in ["berryDeposit", "berryKickIn"]:
            pid = int(vals[2])
        elif kind == "snail" and event in ["getOnSnail", "snailEat"]:
            pid = int(vals[2])
        else:
            continue
        if pid % 2 != int(side == "gold"):
            return
        role = "queen" if pid <= 2 else "drone"
        uid = seats.get((gid, pid))
        source = "login"
        if not uid and role == "queen" and not ratings.loc[gid, side + "_queen_anon"]:
            uid = int(ratings.loc[gid, side + "_queen_id"])
            source = "roster"
        t = (
            c["end_time"]
            if kind == "snail"
            else c["start_time"] + (stamp - start(g)).total_seconds()
        )
        out = dict(move=kind, at=round(t, 3), seat=pid, side=side)
        if not uid:
            return out
        out.update(player=names.get(uid, str(uid)), source=source)
        perf = [
            p
            for p in history.get(str(uid), [])
            if p["role"] == role and p.get("tournament_id")
        ]
        now = next((p for p in perf if p["tournament_id"] == 692), None)
        if now:
            prior = [p for p in perf if p["date"] < now["date"]]
            out.update(
                form=now["form"],
                prior=len(prior),
                rank=1 + sum(p["form"] > now["form"] for p in prior),
                role=role,
            )
            out["peak"] = bool(prior and out["rank"] == 1)
        return out


def enrich(cs):
    clips = [
        json.loads(line)
        for line in open(high / "golden_clips/clip_info.jsonl")
        if video in line
    ]
    for mid in {c["match_id"] for c in cs}:
        group = sorted(
            [c for c in cs if c["match_id"] == mid], key=lambda c: c["start_time"]
        )
        first = ratings.loc[group[0]["game_id"]]
        p = 1 / (1 + math.exp(-first.skill_logit_blue - first.side_logit_blue))
        blue = sum(games[str(c["game_id"])]["winning_team"] == "blue" for c in group)
        assert len({games[str(c["game_id"])]["blue_team"] for c in group}) == 1
        winner = "blue" if blue > len(group) / 2 else "gold"
        chance = p if winner == "blue" else 1 - p
        for c in group:
            c["story"] = dict(
                setWinner=winner,
                openingChance=round(chance, 5),
                upset=chance < 0.5,
                finish=finish(c),
                clips=[
                    dict(start=x["start_seconds"], end=x["end_seconds"])
                    for x in clips
                    if x.get("source_video_id") == video
                    and c["start_time"] <= x["start_seconds"] < c["end_time"]
                ],
            )


if __name__ == "__main__":
    path = Path(__file__).with_name("kq45.json.gz")
    data = json.load(gzip.open(path))
    enrich(data["chapters"])
    temp = path.with_suffix(".tmp")
    with gzip.open(temp, "wt") as f:
        json.dump(data, f, separators=(",", ":"))
    temp.replace(path)
