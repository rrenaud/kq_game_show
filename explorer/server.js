import { createServer } from "node:http";
import { createReadStream } from "node:fs";
import { homedir } from "node:os";
import { stat, readFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const database = fileURLToPath(new URL("./ratings.sqlite", import.meta.url));
function sql(query) {
  return execFileSync("sqlite3", ["-json", database, query], {
    encoding: "utf8",
    maxBuffer: 16 * 1024 * 1024,
  });
}
sql(
  "CREATE TABLE IF NOT EXISTS ratings(candidate TEXT PRIMARY KEY, stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5))",
);
const paths = new Map([
  ["/finals", "./finals.json.gz"],
  ["/kq45", "./kq45.json.gz"],
  ["/", "./index.html"],
  ["/rank.js", "./rank.js"],
  [
    "/sample",
    "../../kq_stream_highlights/public/chapters/tournaments/kq50-finals.json.gz",
  ],
]);
createServer(async (req, res) => {
  try {
    if (req.url === "/ratings") {
      res.setHeader("Cache-Control", "no-store");
      res.setHeader("Content-Type", "application/json");
      try {
        if (req.method === "GET")
          return res.end(sql("SELECT candidate,stars FROM ratings") || "[]");
        if (
          req.method !== "POST" ||
          req.headers["content-type"] !== "application/json"
        )
          return res.writeHead(400).end();
        let raw = "";
        for await (const chunk of req) {
          raw += chunk;
          if (raw.length > 2048) return res.writeHead(413).end();
        }
        const { candidate, stars } = JSON.parse(raw);
        if (
          typeof candidate !== "string" ||
          !candidate ||
          !Number.isInteger(stars) ||
          stars < 0 ||
          stars > 5
        )
          return res.writeHead(400).end();
        const id =
          "CAST(X'" + Buffer.from(candidate).toString("hex") + "' AS TEXT)";
        sql(
          stars
            ? `INSERT OR REPLACE INTO ratings VALUES (${id},${stars})`
            : `DELETE FROM ratings WHERE candidate=${id}`,
        );
        return res.end("{}");
      } catch (error) {
        console.error(error);
        return res.writeHead(500).end();
      }
    }
    if (req.url === "/recording") {
      const video = homedir() + "/Videos/kq/Cab4 DoubleElim [c4HG3NDgD1Y].mp4";
      const { size } = await stat(video);
      const range = req.headers.range?.match(/^bytes=(\d+)-(\d*)$/);
      const start = range ? Number(range[1]) : 0,
        end = Math.min(size - 1, Number(range?.[2] || size - 1));
      if (start > end)
        return res.writeHead(416, { "Content-Range": "bytes */" + size }).end();
      res.writeHead(range ? 206 : 200, {
        "Content-Type": "video/mp4",
        "Accept-Ranges": "bytes",
        "Content-Length": end - start + 1,
        ...(range ? { "Content-Range": `bytes ${start}-${end}/${size}` } : {}),
      });
      const stream = createReadStream(video, { start, end });
      res.on("close", () => stream.destroy());
      return stream.on("error", () => res.destroy()).pipe(res);
    }
    const file = paths.get(req.url);
    if (!file) throw Error();
    const bytes = await readFile(new URL(file, import.meta.url));
    res.setHeader(
      "Content-Type",
      file.endsWith(".js")
        ? "text/javascript"
        : file.endsWith(".gz")
          ? "application/gzip"
          : "text/html; charset=utf-8",
    );
    res.end(bytes);
  } catch {
    res.writeHead(404).end();
  }
}).listen(8790, "127.0.0.1");
