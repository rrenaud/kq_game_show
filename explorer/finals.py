"""Build just the KQ45 grand-finals game matched to two public Twitch clips."""

from kq45 import events, kq, start, add_set_info, add_famine, add_queen_windows, games
from export_predictions import _vectorize_game, _predict_and_assemble
from ebm_model import load_win_model
import gzip, json, datetime
from pathlib import Path

gid = "1582093"
# Visual alignment: game clock 4:36 and 4:39 at 8:00:31 and 8:00:34.
origin = 28554.5
model = load_win_model(str(kq / "model_experiments/ebm/ebm_qf_12m.ebm.pkl"))
pts, left = _predict_and_assemble(_vectorize_game(events[gid], True), model, "groups")
for p in pts:
    p["t"] = round(origin + p["t"], 3)
clips = [
    dict(
        start=28831,
        end=28872.916,
        slug="TubularNaiveSoybeanKeyboardCat-0XWTap9Un_PpI_A9",
        title="tim is a god",
    ),
    dict(
        start=28834,
        end=28843.917,
        slug="AnimatedBashfulDurianPanicVis-XXO0wN-x2y3knfG8",
        title="DON'T GAS HIM UP [Gabs]",
    ),
]
ch = dict(
    game_id=int(gid),
    map="Dusk",
    start_time=origin,
    end_time=origin
    + (
        datetime.datetime.fromisoformat(games[gid]["end_time"]) - start(gid)
    ).total_seconds(),
    model_timelines={
        "ebm": [
            {
                k: p[k]
                for k in ("t", "p", "x", "sx", "sv", "sr", "ee", "bc", "pw")
                if k in p
            }
            for p in pts
        ]
    },
    story=dict(clips=clips),
)
add_set_info(ch)
add_famine(ch)
add_queen_windows(ch)
with gzip.open(Path(__file__).with_name("finals.json.gz"), "wt") as f:
    json.dump(dict(video_id="zNXB0IZUA4I", chapters=[ch]), f)
print(ch["both_won"], [(p["t"], p["p"]) for p in pts if 28826 < p["t"] < 28835])
