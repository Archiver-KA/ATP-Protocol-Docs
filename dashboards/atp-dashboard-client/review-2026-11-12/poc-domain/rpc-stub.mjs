import http from "node:http";
const st = { calls: [], codeFor: {}, callResult: "0x" + "0".repeat(63) + "1", delayCall: 0, blockOffset: 0 };
http.createServer(async (req, res) => {
  let body = ""; for await (const c of req) body += c;
  if (req.url.startsWith("/__")) {
    const u = new URL(req.url, "http://x");
    if (u.pathname === "/__calls") { res.end(JSON.stringify(st.calls)); return; }
    if (u.pathname === "/__reset") { st.calls = []; res.end("ok"); return; }
    if (u.pathname === "/__set") { Object.assign(st, JSON.parse(body)); res.end("ok"); return; }
  }
  const one = async (r) => {
    st.calls.push({ m: r.method, p: JSON.stringify(r.params).slice(0, 120), t: Date.now() });
    let result = null;
    if (r.method === "eth_chainId") result = "0x61";
    else if (r.method === "eth_getBlockByNumber") { if (st.delayBlock) await new Promise((x) => setTimeout(x, st.delayBlock)); result = { number: "0x1", hash: "0x" + "11".repeat(32), parentHash: "0x" + "00".repeat(32), timestamp: "0x" + (Math.floor(Date.now() / 1000) + st.blockOffset).toString(16), transactions: [], baseFeePerGas: "0x1", gasLimit: "0x1", gasUsed: "0x0", miner: "0x" + "00".repeat(20), nonce: "0x0000000000000000", difficulty: "0x0", totalDifficulty: "0x0", extraData: "0x", logsBloom: "0x" + "00".repeat(256), receiptsRoot: "0x" + "00".repeat(32), sha3Uncles: "0x" + "00".repeat(32), size: "0x1", stateRoot: "0x" + "00".repeat(32), transactionsRoot: "0x" + "00".repeat(32), uncles: [], mixHash: "0x" + "00".repeat(32) }; }
    else if (r.method === "eth_getCode") result = st.codeFor[String(r.params[0]).toLowerCase()] ?? "0x";
    else if (r.method === "eth_call") { if (st.delayCall) await new Promise((x) => setTimeout(x, st.delayCall)); result = st.callResult; }
    else result = "0x";
    return { jsonrpc: "2.0", id: r.id, result };
  };
  const j = JSON.parse(body);
  const out = Array.isArray(j) ? await Promise.all(j.map(one)) : await one(j);
  res.setHeader("content-type", "application/json"); res.end(JSON.stringify(out));
}).listen(9545, "127.0.0.1");
