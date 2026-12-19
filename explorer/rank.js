export const groups = {
  "Queen lives": ["blue_eggs", "gold_eggs"],
  Snail: ["snail"],
  Berries: ["blue_berries", "gold_berries"],
  Pieces: ["blue_warriors", "gold_warriors", "blue_workers", "gold_workers"],
  Gates: ["maidens"],
};
export function score(x) {
  const values = Object.values(groups).map((keys) =>
    keys.reduce((s, k) => s + (x[k] ?? 0), 0),
  );
  const sum = values.reduce((s, v) => s + v, 0);
  return {
    values,
    cancellation: Math.max(
      0,
      values.reduce((s, v) => s + Math.abs(v), 0) - Math.abs(sum),
    ),
  };
}
// Collapse simultaneous events and start with the last observed pre-window odds.
export function motion(points, i, seconds) {
  const end = points[i],
    from = end.t - seconds;
  let rise = 0,
    fall = 0,
    last = end.p;
  for (let j = i - 1; j >= 0; j--) {
    const point = points[j];
    if (point.t === points[j + 1].t) continue;
    const delta = last - point.p;
    rise += Math.max(0, delta);
    fall += Math.max(0, -delta);
    last = point.p;
    if (point.t <= from) break;
  }
  const reversal = 100 * Math.min(rise, fall);
  return {
    reversal,
    chaos: reversal * 4 * end.p * (1 - end.p),
    goldStart: 100 * (1 - last),
  };
}
export function rank(data, model, seconds = 4) {
  const rows = [];
  for (const ch of data.chapters) {
    const timeline = ch.model_timelines?.[model] ?? [];
    const video =
      data.videos?.[ch.video_source]?.video_id ??
      ch.video_source ??
      data.video_id;
    for (let i = 0; i < timeline.length; i++) {
      const { t, p, x } = timeline[i];
      if (
        !x ||
        !Number.isFinite(t) ||
        !(p > 0 && p < 1) ||
        t < ch.start_time ||
        t >= ch.end_time ||
        timeline[i + 1]?.t === t
      )
        continue;
      if (
        !Object.values(groups)
          .flat()
          .some((k) => k in x)
      )
        continue;
      const result = score(x);
      if (!Number.isFinite(result.cancellation)) continue;
      rows.push({
        ...result,
        ...motion(timeline, i, seconds),
        queenRisk: ch.queen_windows
          ?.filter((w) => w.first <= t && t < w.last)
          .map((w) => w.team)
          .join(" + "),
        famine: ch.famine_windows?.some(([from, to]) => t >= from && t < to),
        game: ch.game_id,
        map: ch.map,
        video,
        t,
        start: ch.start_time,
        gold: 100 * (1 - p),
      });
    }
  }
  return rows.sort((a, b) => b.cancellation - a.cancellation || a.t - b.t);
}

// Keep the model odds and cancellation intact. Only the selection order changes.
export function storyOrder(rows, chapters, mode, preferFamine) {
  const byGame = new Map(chapters.map((c) => [c.game_id, c]));
  const output = [];
  for (const r of rows) {
    const ch = byGame.get(r.game),
      story = ch.story;
    const finish = story?.finish;
    const peak = finish?.peak && finish.at - r.t >= 3 && finish.at - r.t <= 7;
    const clip = story?.clips?.find((c) => c.start > r.t && c.start - r.t <= 4);
    if (
      (mode === "peak" && !peak) ||
      (mode === "upset" && !story?.upset) ||
      (mode === "clip" && !clip)
    )
      continue;
    const jump =
      mode !== "off" && mode !== "clip" && finish?.peak && finish.at - r.t > 7;
    const bonus =
      mode !== "off" && (clip || peak || jump)
        ? {
            start: jump && !clip ? finish.at - 7 : r.t,
            end: clip ? clip.end : ch.end_time + 3,
            anchor: clip ? clip.start : finish.at,
            kind: clip ? "clip" : jump ? "jump" : "finish",
          }
        : null;
    const priority =
      (bonus?.kind === "clip" ? 12 : bonus ? 4 : 0) +
      (preferFamine && r.famine ? 2 : 0) +
      (mode !== "off" && story?.upset ? 1 : 0);
    output.push({ ...r, bonus, priority });
  }
  return output.sort(
    (a, b) =>
      b.priority - a.priority ||
      (a.bonus?.kind === "clip" && b.bonus?.kind === "clip"
        ? b.t - b.bonus.anchor - (a.t - a.bonus.anchor)
        : 0) ||
      (a.bonus && b.bonus && a.bonus.kind !== "clip" && b.bonus.kind !== "clip"
        ? Math.abs(a.gold - 50) - Math.abs(b.gold - 50)
        : 0) ||
      b.cancellation - a.cancellation,
  );
}
