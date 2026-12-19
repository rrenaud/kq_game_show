import { season, title, rounds } from "./rounds.json";
export default {
  async fetch(req, { DB }) {
    const reply = (data, status = 200, token) =>
      Response.json(data, {
        status,
        headers: {
          "Cache-Control": "no-store",
          ...(token
            ? {
                "Set-Cookie":
                  "player=" +
                  token +
                  "; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000" +
                  (req.url.startsWith("https:") ? "; Secure" : ""),
              }
            : {}),
        },
      });
    if (new URL(req.url).pathname != "/api") return reply({}, 404);
    const query = (sql, ...args) => DB.prepare(sql).bind(...args);
    let id =
      req.headers
        .get("Cookie")
        ?.match(/(?:^|; *)player=([a-f0-9-]{36})\b/)?.[1] || "";
    let user = await query("SELECT name FROM players WHERE id=?", id).first();
    let token,
      picked = null;
    const answered = async () =>
      new Map(
        (
          await query(
            "SELECT round,side,points FROM picks WHERE season=? AND player=?",
            season,
            id,
          ).all()
        ).results.map((p) => [p.round, { side: p.side, points: p.points }]),
      );
    const next = async () => {
      const picks = await answered();
      return rounds.find((r) => !picks.has(r.id));
    };
    if (req.method === "POST") {
      if (req.headers.get("content-type") !== "application/json")
        return reply({}, 415);
      const body = await req.json().catch(() => null);
      if (!user) {
        const name = body?.name;
        if (typeof name !== "string" || !/^[a-z0-9_-]{2,20}$/i.test(name))
          return reply({ error: "Choose 2–20 letters, digits, _ or -." }, 400);
        id = token = crypto.randomUUID();
        if (
          !(
            await query(
              "INSERT OR IGNORE INTO players VALUES (?,?)",
              id,
              name,
            ).run()
          ).meta.changes
        )
          return reply({ error: "Name taken. Try another." }, 409);
        user = { name };
      } else {
        // Picks are keyed by clip (game id), so reordering rounds keeps answers.
        const { id: clip, side } = body || {};
        const r = rounds.find((r) => r.id === clip);
        if (
          body?.season !== season ||
          !r ||
          clip !== (await next())?.id ||
          !["over", "under"].includes(side)
        )
          return reply({ error: "Refresh to get the current round." }, 400);
        const delta = (r.winner === "gold" ? 100 : 0) - r.gold;
        await query(
          "INSERT OR IGNORE INTO picks VALUES (?,?,?,?,?)",
          season,
          id,
          clip,
          side,
          side === "over" ? delta : -delta,
        ).run();
        picked = rounds.indexOf(r);
      }
    }
    const picks = await answered();
    // History follows play order; round is the position in that order.
    const history = rounds.flatMap((r, round) =>
      picks.has(r.id) ? [{ ...r, ...picks.get(r.id), round }] : [],
    );
    // Others' scores reveal outcomes, so the board unlocks after the last pick.
    const board = !rounds.some((r) => !picks.has(r.id))
      ? (
          await query(
            "SELECT name,sum(points) score,count(*) played FROM picks JOIN players ON player=id WHERE season=? GROUP BY player ORDER BY score DESC,played DESC,name LIMIT 20",
            season,
          ).all()
        ).results
      : null;
    const r = rounds.find((r) => !picks.has(r.id));
    return reply(
      {
        title,
        season,
        name: user?.name,
        history,
        board,
        total: rounds.length,
        // Index into history of the round just answered, for the result view.
        picked:
          picked === null ? null : history.findIndex((h) => h.round === picked),
        current: r && {
          id: r.id,
          // Position in play order; answers can be out of order after a reorder.
          position: rounds.indexOf(r),
          state: r.state,
          clip: r.clip,
          fallback: r.fallback,
          start: r.start,
          map: r.map,
          gold: r.gold,
        },
      },
      200,
      token,
    );
  },
};
