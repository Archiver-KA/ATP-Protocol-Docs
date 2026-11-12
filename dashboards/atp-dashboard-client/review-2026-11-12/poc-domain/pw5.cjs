const { chromium, viemAcct, wallet } = require("./pwlib.cjs");
(async () => {
  const { a } = await viemAcct();
  const me = a.privateKeyToAccount(a.generatePrivateKey());
  const b = await chromium.launch(); const ctx = await b.newContext();
  await wallet(ctx, { account: me, captured: [] });
  const p = await ctx.newPage(); const errs = []; p.on("pageerror", e => errs.push(String(e).slice(0,100))); p.on("console", m => { if (m.type()==="error") errs.push(m.text().slice(0,100)); });
  const key = `atp-domain-offers:v2:bsc-testnet:${me.address.toLowerCase()}`;
  await p.goto("http://127.0.0.1:3300/domains?tab=drafts", { waitUntil: "domcontentloaded" });
  await p.evaluate(([k]) => localStorage.setItem(k, JSON.stringify({ v: 2, records: [{ id: "0x"+"c3".repeat(32), status: "draft", templateId: "blank", form: { items: [null] }, createdAt: 1, updatedAt: 2 }] })), [key]);
  await p.goto("http://127.0.0.1:3300/domains?tab=drafts", { waitUntil: "networkidle" }); await p.waitForTimeout(2500);
  console.log("MAIN:", (await p.innerText("main")).replace(/\n+/g," | ").slice(0,300), "| notice:", await p.locator("[data-testid=storage-notice]").count());
  await p.goto("http://127.0.0.1:3300/domains?tab=templates", { waitUntil: "networkidle" }); await p.waitForTimeout(2000);
  console.log("templates tab notice:", await p.locator("[data-testid=storage-notice]").count(), (await p.innerText("main")).replace(/\n+/g," | ").slice(0,160));
  await p.goto("http://127.0.0.1:3300/domains/"+"0x"+"c3".repeat(32), { waitUntil: "networkidle" }); await p.waitForTimeout(2000);
  console.log("setup page main:", (await p.innerText("main")).replace(/\n+/g," | ").slice(0,200));
  await b.close();
})();
