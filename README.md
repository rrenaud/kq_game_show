# Who would win?

Watch four seconds of Killer Queen, then take the over or under on KQuity's win probability for Gold. Live at https://kq-show.kquity.workers.dev

![Round 13 frozen during a berry famine, with KQuity's odds and the game state at the freeze](docs/screenshot.png)

Run `npm ci`, `npm run setup`, then `npm run dev`. The trial at http://localhost:8787 uses D1 for picks and scores. Running `node smoke.mjs` creates one test leaderboard entry.

## KQ45 first cut

Run `python explorer/cut.py` to rebuild from the explorer ratings, the aligned Cab 4 dataset, local gameplay crop and KQuity HiveMind game CSV. Requires FFmpeg with libx264.

Gold odds come from cb-54, KQuity's preferred model (models/catboost_599 on prune: 54 berry features, 599 trees). Run `OPENBLAS_NUM_THREADS=1 python explorer/cb54.py` after rebuilding KQ45 to refresh explorer/cb54.json.gz. It sends the Cab 4 events to prune over ssh and featurizes them with KQuity's own `berry_difficulty` replay in `~/envs/kquity` (CatBoost 1.2.10), giving one state per event on the EBM timeline's clock. Each freeze uses the last state at or before it. The cut list keeps the EBM Gold % in its ebm column, and ties between moments still use EBM odds, so changing models doesn't reorder footage. The generated MP4 is ignored by Git, so keep a copy or regenerate before deploying. The reel is loaded once in the browser to support precise seeking.

Each five-second segment contains four seconds of gameplay and one second of still footage. The reel is mirrored left to right so players are less likely to recognize the broadcast. Team colors are unchanged. The first segment per game is scored. The highest rating wins ties between moments, then the closer-to-even odds. Extra moments follow the scored segments and can be replayed after answering. The cut list records the source freeze (t) and reel start in seconds. The reel name hashes only the footage (game, t and start). cut.py reuses an existing reel instead of re-encoding it. The first reel, reel-fe1dd42d, keeps its original name. Only footage before the freeze is included.

To stream from YouTube instead of bundling the MP4, upload the reel (public/clips/reel-<hash>-mirror.mp4) as unlisted (embeddable, not made for kids) and add `{"reel-<hash>": "<video id>"}` to explorer/youtube.json before running cut.py, or swap the clip URLs in rounds.json for `https://youtu.be/<video id>`. The YouTube link survives odds changes because the footage is unchanged. The leaderboard is sent only to players who have finished every round, since others' scores would reveal outcomes.

Picks are stored per clip (the round's game id), not per position, so changing the play order (play_last in cut.py) keeps answers and players resume at their first unanswered clip. Changing odds or outcomes still needs a new season.

Keep the generated rounds.json private. Use a fresh season ID when changing live questions or answers. The builder uses the reel name plus the model, e.g. reel-fe1dd42d-cb54. Names persist across seasons.

## Cloudflare

Run npx wrangler login and npx wrangler d1 create kq-show. Replace the placeholder database_id in wrangler.toml with the returned ID. Then run:

```sh
npx wrangler d1 execute kq-show --remote --file=schema.sql
npx wrangler deploy
```

Redeploy after editing rounds or bundled clips (`npx wrangler deploy`, a few seconds). Only public/ is served as static content. The mirrored reel in public/clips is the fallback when YouTube can't play part of the video. This is a casual points game. Clearing cookies loses access to a name and allows a new identity. Players can share answers.

## Local candidate explorer

Run `npm run explore` and open http://127.0.0.1:8790. The local server defaults to KQ45 Cab 4 and falls back to the sibling KQ50 finals sample when KQ45 data is absent. Load chapters accepts a highlights JSON or gzipped JSON with absolute video times and grouped EBM contributions in chapters[].model_timelines[model][].x. Attach a matching local recording for playback. Positive offset moves playback later. YouTube embeds use approximate whole seconds and may be unavailable.

Ranking uses only cancellation across the five Why groups, in raw logits. It keeps the last event per timestamp inside each chapter, skipping terminal probabilities. Best per game shows each game's peak. All events lets you choose alternatives. Bars scale to the largest absolute group in the selected state, with a minimum scale of one logit.

Export picks before changing datasets, changing models or reloading. Picks are held in memory. The JSON shortlist uses original video seconds (t), Gold percentages, and global lead-in and offset settings at export. It deliberately omits outcomes. The explorer stays outside the public Worker assets.

Run `node --test explorer/rank.test.js` for ranking tests.

### KQ45 Cab 4

The explorer streams the original Cab4 DoubleElim recording from ~/Videos/kq over loopback. Leave the video offset at zero for this file. The state panel follows playback using the latest event and extrapolates snail movement between events. Eggs are deducted on queen death, before the visible respawn. Piece rows use the highlights worker order and form flags. The probability and attribution bars stay fixed at the selected candidate.

To regenerate the local dataset run `OPENBLAS_NUM_THREADS=1 python explorer/kq45.py` with the sibling KQuity and kq_stream_highlights repositories and their local caches. The builder uses HiveMind tournament 692, bracket 1245, cabinet kq404 and the ebm_qf_12m model. It correlates each game's event sounds against the original audio around the estimated stream start, storing each correction and peak z-score in the chapter. The exported times already include those corrections.

The explorer requires the sqlite3 CLI. Ratings persist in explorer/ratings.sqlite on the machine running the server. Each video ID, game ID and event timestamp identifies one rating, shared across models and browsers. Changing alignment timestamps can change that identity. The Rated view lists all rated events for the current data and map. Ratings are independent of temporary saved picks and included in picks exported after saving.

### Highlight priority

After rebuilding KQ45, run `python explorer/stories.py` with pandas, pyarrow and the sibling KQTrueSkill results. This adds editor-only set outcomes and finish metadata. The opening underdog is the side below 50% in the first game's production pregame ratings. A career high compares KQTrueSkill tournament form to earlier recorded tournaments in the same role, requiring at least one prior result. Named finishes use seat logins or inferred queens. Missing player histories remain unclassified.

Default priority favors archived clips, career highs, famine, then set upsets. Career-high games favor even odds and can jump ahead to the final play. Career-best finishes mode focuses on the 3–7 seconds before the move. Archived clips use the preceding four seconds from golden_clips/clip_info.jsonl. The exported bonus start/end are absolute recording seconds before manual offset. The trial reel contains the guessing clips only. Finish footage stays in the explorer.

### Chaos ranking

Chaos first ranks the selected lead-in by the smaller of total positive and total negative probability movement (in percentage points), multiplied by 4p(1−p) for the freeze probability. Simultaneous events count once. It uses the last observation at or before the start and ignores future events. This favors reversals over steady movement. Select Story & cancellation for the previous ordering.

Run `node explorer/chaos.mjs` to write one four-second candidate per non-sweep Cab 4 game to explorer/chaos/candidates.csv and cut the top five local gameplay clips using ffmpeg. This fixed preset requires at least 30 seconds elapsed and 10 remaining. It does not require or infer any community clip links.

### KQ45 Twitch archive

Open the Cab 2 link in the explorer for the two overlapping kqchi Twitch clips from the same game (1582093). Rebuild with `python explorer/finals.py`. The HIVE YouTube replay at 8:00:31 and 8:00:34 matches the opening frames at game clocks 4:36 and 4:39. Alignment uses a whole-second visual clock, so the nearest preceding EBM states are approximate. The Twitch follow-up links open the original clips. These are separate from the Cab 4 ranking and the clip titles are hidden during selection.

## TODO ideas

- [ ] **Find guessing rounds from community clips.** Start with the KQ45 tournament channel in Chicago KQ Discord and the national KQA Discord archive. Look for Twitch and YouTube links. Match each clip to its original broadcast, cabinet and HiveMind game using the visible game clock and team names. Group overlapping clips of the same play so they produce one question. Test freezing just before the clip against freezing a few seconds before the decisive move, then show the original clip as bonus footage after the pick. Compare viewer ratings with chaos-selected rounds. The two Cab 2 clips above are a first test case.
