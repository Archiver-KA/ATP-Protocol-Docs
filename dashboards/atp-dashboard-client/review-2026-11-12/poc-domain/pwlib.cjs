const { chromium } = require(require("child_process").execSync("npm root -g").toString().trim() + "/playwright");
async function viemAcct() { const v = await import("/path/to/review-domain/src/node_modules/viem/_esm/index.js"); const a = await import("/path/to/review-domain/src/node_modules/viem/_esm/accounts/index.js"); return { v, a }; }
async function wallet(ctx, { account, captured }) {
  await ctx.exposeBinding("__rpc", async (_s, method, params) => {
    captured.push({ method, params });
    if (method === "eth_signTypedData_v4") { const td = JSON.parse(params[1]); const { types, domain, message, primaryType } = td; delete types.EIP712Domain; return await account.signTypedData({ domain, types, primaryType, message }); }
    if (method === "eth_sendTransaction") throw Object.assign(new Error("captured, not sent"), { code: 4001 });
    return null;
  });
  await ctx.addInitScript((addr) => {
    const l = {};
    const p = { request: async ({ method, params }) => {
      if (method === "eth_accounts" || method === "eth_requestAccounts") return [addr];
      if (method === "eth_chainId") return "0x61";
      if (method === "wallet_switchEthereumChain") return null;
      const r = await window.__rpc(method, params);
      if (method.startsWith("eth_sign") || method === "personal_sign") return r;
      throw new Error("unsupported " + method);
    }, on: (e, f) => { (l[e] ||= []).push(f); }, removeListener() {} };
    window.ethereum = p;
    try { if (!localStorage.getItem("atp-wallet")) localStorage.setItem("atp-wallet", JSON.stringify({ rdns: "injected", name: "Browser wallet" })); } catch {}
  }, account.address);
}
module.exports = { chromium, viemAcct, wallet };
