# Gold, Blue, Chaos
## Implementation plan for KQ Game Show

[Repository baseline](https://github.com/rrenaud/kq_game_show/tree/e6e5be4aa69a13aad9299e891e7f7b460e37e883) · Proposed MVP · Keep the existing single-clip game playable.

### What the player sees

> Watch three games. Back Gold in one, Blue in another, and pick the game where the odds will swing the most over the next ten seconds. Use each pick once.

Play A, B and C in sequence. Each plays for four seconds and freezes. Leave all three stills and Gold odds available. Let the player replay any clip, change assignments, then lock the round with one tap. Show the potential gain and loss on each pick before lock.

**The picks are bets, not clues about the answer key.** All three games can end in Gold wins. The Chaos pick gets paid solely for volatility, regardless of the winner. Never construct triples by choosing one winner of each color and a chaotic leftover. That would change the odds and let players reason from the selection process.

### 1. Build one playable round first

Use three fixture clips, a single player and a local scoring function. Start with the replay controls in `public/index.html`. On phones, stack three compact rows with a still, odds and a replay button. Show the active video above them. On desktop, use three columns. Generate stills at the freeze from the source crop with the same mirroring as the reel. Keep the existing YouTube and MP4 playback paths.

Use three labeled buttons per clip. Moving an assigned label to another clip swaps labels if both clips have picks, otherwise it clears the previous assignment. Make the third assignment automatic after two choices. Keep it editable. Disable lock until all clips have played and all three labels are assigned. Support keyboard and touch without requiring drag gestures.

**First playtest:** Have someone play one round and explain why their Chaos pick won or lost. If they think it means “closest game” or “biggest upset,” fix the reveal before building a season.

### 2. Settle the bets

Keep the current game's integer percentage scoring. Let G be the displayed Gold percentage at the freeze and Y be 100 for a Gold win or 0 for a Blue win.

| Pick | Points | Example |
| --- | ---: | --- |
| Gold | Y − G | At 65% Gold, win 35 or lose 65 |
| Blue | G − Y | At 40% Gold, win 40 or lose 60 |
| Chaos | +60 for highest volatility, −30 otherwise | A random choice averages zero |

Add the three scores. If k clips tie for highest volatility, each tied clip pays 90/k − 30. Compare at fixed precision. Three identical scores make Chaos a push. The proposed Chaos payout has a standard deviation of about 42 points for a random pick without ties, close to a directional bet near even odds. Tune only between seasons.

**Worked reveal.** A has 65% Gold and Gold wins. B has 40% Gold and Blue wins. C swings most. Gold A, Blue B, Chaos C earns 35 + 40 + 60 = **135**. If A swings most instead, the same picks earn **45**. A still pays its Gold bet.

### 3. Compute Chaos offline

Add `explorer/triples.py`. Join the scored cuts from `explorer/cut.py` to the per-game timelines in `explorer/cb54.json.gz` by game ID. Use source video time t from the cut, never the reel seek offset. Confirm probability units against the existing freeze calculation. Require the rounded initial value to match the displayed odds.

1. Sample Gold probability at t and every 0.5 seconds through t + 10 seconds, giving 21 values. At each sample take the last event at or before it. Use unrounded probabilities converted to integer basis points.
2. If the game ends during the window, insert the official outcome at the verified end time and hold it at 0 or 10,000 thereafter. Reject missing coverage, clock mismatches or unverified endings. Silence between events is valid.
3. Compute V = sum of the 20 squared consecutive changes. Rank by V. For the reveal, display sqrt(V)/100 in percentage points, with all three traces on identical 0–100% axes. Rank before rounding.
4. Test a flat 50% trace (0), a 50→70% jump (20 displayed), and 50→70→50% on successive ticks (28.3 displayed). The reversal beats the single jump. A game ending at the freeze is ineligible.

The half-second grid and ten-second window are initial design choices. Inspect examples where one terminal jump beats repeated swings. Compare 0.25, 0.5 and 1 second sampling on the same triples. If winners frequently flip, inspect footage for model flicker and timing errors before settling on the rule.

### 4. Make a reproducible pilot season

- Aim for five triples from 15 distinct games. Start with the existing scored cut per game. Use a fixed seed, group similar starting odds together and shuffle A/B/C within each triple. Target a spread of at most ten percentage points between the highest and lowest Gold odds. Report unmatched games and use fewer rounds if necessary.
- Match using only information available at freeze time. Near-even games have more room to swing. Check how often “pick closest to 50%” wins Chaos versus the one-third baseline. Report ties separately. Compare directional scores to random assignments too.
- Write private `triples.json` outside `public/`. Store a stable triple ID from sorted game IDs and freeze times, display order, clip references, odds, outcomes, sampled paths and V. Version the season by model, cuts, grouping, settlement rules and outcomes. Reordering rounds alone should preserve picks.
- The current reel stops at the freeze. Use animated charts for the first reveal. Future footage requires a separate cut. Avoid using games whose outcomes a player already saw in classic mode for a competitive season. Reused clips are fine for the pilot.

### 5. Persist one atomic pick per triple

Extend `worker.js` with `/api/triples`, reusing the player cookie and name. Keep `/api` and existing picks intact. Add a separate table in `schema.sql` with season, player, triple_id, gold_id, blue_id, chaos_id and three integer score components. Primary key (season, player, triple_id).

- Before lock, explicitly allowlist clip IDs, playback references, stills, freeze state and odds. Keep outcomes, future paths and volatility server-side. Test the response recursively.
- Submit season, triple ID and three assigned clip IDs. Verify the current unanswered triple and an exact permutation of its IDs. Compute points on the Worker. Ignore client scores.
- Insert once with conflict handling and read back the stored row. Retries return the original reveal. Conflicting submissions cannot overwrite it. Check for an existing row before rejecting an out-of-order retry. Reject stale seasons.
- Resume at the first unanswered triple. Reveal all three results together, highlight the largest swings, then show score components and total. Keep a separate leaderboard for finishers. Preserve the existing restriction on seeing other scores before completion.

### 6. Verify and decide whether to ship

Run the original `node smoke.mjs` and add `smoke-triples.mjs` against local D1. Cover all six assignments, same-color sweeps, two- and three-way ties, early endings, wrong season, repeated IDs, concurrent double submits, reload after lock and incomplete leaderboard access. Enumerate the six permutations for every fixture and assert mean total points is zero.

Playtest on a phone with sound off. Record time to lock, replays per clip, assignment changes, completion and whether players can explain the reveal. Ask which moment they expected to swing the odds. A five-round pilot can expose confusion. It cannot establish forecasting skill. For a larger test, compare players against odds-only strategies on unseen triples and estimate uncertainty by resampling triples, since players share the same outcomes.

**Ship the pilot when** players can explain all three bets after one reveal, the replay never shows future footage, and a refresh or duplicate submission cannot change a settled score.
