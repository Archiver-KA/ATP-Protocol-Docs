// Counting forwarding proxy to the public BSC testnet RPC, with optional failure injection after K calls.
import http from "node:http";
const UP = "https://bsc-testnet-rpc.publicnode.com";
const counts = {}; let total = 0; let failAfter = null; let seen = 0;
http.createServer(async (req, res) => {
  if (req.url === "/__counts") { res.end(JSON.stringify({ total, counts })); return; }
  if (req.url === "/__reset") { total = 0; seen = 0; failAfter = null; for (const k in counts) delete counts[k]; res.end("ok"); return; }
  const m = /^\/__failafter\/(\d+)/.exec(req.url); if (m) { failAfter = Number(m[1]); seen = 0; res.end("ok"); return; }
  const chunks = []; for await (const c of req) chunks.push(c);
  const body = Buffer.concat(chunks).toString();
  let n = 1; try { const j = JSON.parse(body); const arr = Array.isArray(j) ? j : [j]; n = arr.length; for (const r of arr) { total++; counts[r.method] = (counts[r.method] ?? 0) + 1; } } catch {}
  seen += n;
  if (failAfter !== null && seen > failAfter) { res.writeHead(500, { "content-type": "text/plain" }); res.end("upstream exploded"); return; }
  let up; try { up = await fetch(UP, { method: "POST", headers: { "content-type": "application/json" }, body }); } catch (e) { res.writeHead(502); res.end("proxy upstream error"); return; }
  res.writeHead(up.status, { "content-type": "application/json" }); res.end(await up.text().catch(() => ""));
}).listen(4555, "127.0.0.1");
