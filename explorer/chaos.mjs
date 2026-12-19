import { rank } from "./rank.js";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { execFileSync } from "node:child_process";
import { homedir } from "node:os";
import { fileURLToPath } from "node:url";
const data = JSON.parse(
  gunzipSync(readFileSync(new URL("kq45.json.gz", import.meta.url))),
);
const chapters = new Map(
  data.chapters.filter((c) => c.both_won).map((c) => [c.game_id, c]),
);
const out = fileURLToPath(new URL("chaos/", import.meta.url));
mkdirSync(out, { recursive: true });
const csv = [
  "game_id,map,start_seconds,freeze_seconds,gold_start_pct,gold_freeze_pct,reversal_pp,chaos",
];
for (const r of rank(data, "ebm").sort((a, b) => b.chaos - a.chaos)) {
  const c = chapters.get(r.game);
  if (!c || r.queenRisk || r.t < c.start_time + 30 || r.t > c.end_time - 10)
    continue;
  chapters.delete(r.game);
  const start = (r.t - 4).toFixed(3);
  csv.push(
    [
      r.game,
      r.map,
      start,
      r.t,
      r.goldStart.toFixed(2),
      r.gold.toFixed(2),
      r.reversal.toFixed(2),
      r.chaos.toFixed(2),
    ].join(","),
  );
  if (csv.length <= 6)
    execFileSync("ffmpeg", [
      "-loglevel",
      "error",
      "-y",
      "-ss",
      start,
      "-i",
      homedir() + "/Videos/kq/Cab4 DoubleElim [c4HG3NDgD1Y] gameplay.mp4",
      "-t",
      "4",
      "-c:v",
      "libx264",
      "-preset",
      "fast",
      "-crf",
      "19",
      "-c:a",
      "aac",
      "-movflags",
      "+faststart",
      out + r.game + ".mp4",
    ]);
}
writeFileSync(out + "candidates.csv", csv.join("\n") + "\n");
