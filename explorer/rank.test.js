import test from "node:test";
import assert from "node:assert/strict";
import { rank, score, storyOrder, motion } from "./rank.js";
test("within-group offsets and omitted concepts do not produce cancellation", () => {
  assert.equal(
    score({ blue_eggs: 1, gold_eggs: -1, map: -2, snail: 2 }).cancellation,
    0,
  );
  assert.equal(
    score({ blue_workers: 2, gold_warriors: -1, maidens: -3 }).cancellation,
    2,
  );
});
test("only final state at a timestamp counts, with no balance weighting", () => {
  const point = (t, p, snail) => ({ t, p, x: { snail, maidens: -snail } });
  const chapters = [
    {
      start_time: 0,
      end_time: 12,
      model_timelines: {
        ebm: [
          point(1, 0.5, 9),
          point(1, 0.5, 1),
          point(2, 0.95, 2),
          point(3, 0, 10),
          point(12, 0.5, 12),
        ],
      },
    },
  ];
  const rows = rank({ chapters }, "ebm");
  assert.deepEqual(
    rows.map((r) => r.t),
    [2, 1],
  );
  assert.equal(Math.round(rows[0].gold), 5);
});
test("career-best finishes support both a balanced question and a late freeze", () => {
  const chapters = [
    {
      game_id: 1,
      end_time: 100,
      story: { finish: { peak: true, at: 99 }, upset: true },
    },
  ];
  const rows = [
    { game: 1, t: 94, gold: 3, cancellation: 2 },
    { game: 1, t: 44, gold: 49, cancellation: 1 },
  ];
  const first = storyOrder(rows, chapters, "prefer", false)[0];
  assert.equal(first.t, 44);
  assert.equal(first.bonus.start, 92);
  assert.deepEqual(
    storyOrder(rows, chapters, "peak", false).map((r) => r.t),
    [94],
  );
  assert.equal(storyOrder(rows, chapters, "off", false)[0].bonus, null);
});
test("clip candidates precede the start, closest first", () => {
  const chapters = [{ game_id: 1, story: { clips: [{ start: 25, end: 40 }] } }];
  const rows = [20, 22, 24, 25].map((t) => ({
    game: 1,
    t,
    cancellation: 30 - t,
  }));
  assert.deepEqual(
    storyOrder(rows, chapters, "clip", false).map((r) => r.t),
    [24, 22],
  );
});
test("chaos rewards reversals, ignores simultaneous updates and future moves", () => {
  const pts = [0.5, 0.7, 0.1, 0.6, 0.5, 0.99].map((p, i) => ({
    p,
    t: [0, 1, 2, 2, 4, 5][i],
  }));
  assert.equal(motion(pts, 1, 4).chaos, 0);
  assert.ok(Math.abs(motion(pts, 4, 4).chaos - 20) < 1e-6);
  assert.equal(motion(pts, 4, 2).chaos, 0);
});
