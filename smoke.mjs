const nickname = "Test_" + crypto.randomUUID().slice(0, 10);
import assert from "node:assert/strict";
let cookie = "";
async function post(body) {
  const response = await fetch("http://localhost:8787/api", {
    method: "POST",
    headers: { cookie, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  assert.equal(response.status, 200);
  cookie = response.headers.get("set-cookie")?.split(";")[0] ?? cookie;
  return response.json();
}
const user = await post({ name: nickname });
assert.equal(user.current.winner, undefined);
const pick = (index, side) => post({ index, side, season: user.season });
assert.equal((await pick(1, "under")).history.length, 0);
let state = user,
  score = 0;
for (let i = 0; i < user.total; i++) {
  const { gold } = state.current;
  assert.equal(state.current.winner, undefined);
  state = await pick(i, "over");
  const r = state.history[i];
  score += (r.winner === "gold" ? 100 : 0) - gold;
  assert.equal(r.points, (r.winner === "gold" ? 100 : 0) - gold);
  assert.equal((await pick(i, "under")).history[i].side, "over");
}
assert.equal(state.current, undefined);
const row = state.board.find((r) => r.name === nickname);
if (row) assert.equal(row.score, score);
