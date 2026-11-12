const { chromium, viemAcct, wallet } = require("./pwlib.cjs");
const L = require("./links2.json");
(async () => {
  const { a } = await viemAcct();
  const buyer = a.privateKeyToAccount(a.generatePrivateKey());
  const b = await chromium.launch(); const ctx = await b.newContext(); const cap = [];
  await wallet(ctx, { account: buyer, captured: cap });
  const p = await ctx.newPage();
  const state = async () => { await p.waitForTimeout(1800); const ids = ["offer-terms","item-chooser","offer-refused","offer-block"]; const r = {}; for (const i of ids) r[i] = await p.locator(`[data-testid=${i}]`).count(); r.item = (await p.locator("[data-testid=checkout-item]").allInnerTexts()).join(); return JSON.stringify(r); };
  const base = "http://127.0.0.1:3300/atoms/new?o=";
  for (const [label, url] of [
    ["two, item=b", base + L.two + "&item=b"],
    ["two, no item", base + L.two],
    ["two, item=zzz", base + L.two + "&item=zzz"],
    ["two, item=a&item=b", base + L.two + "&item=a&item=b"],
    ["two, item=A (case)", base + L.two + "&item=A"],
    ["two, item=a%20", base + L.two + "&item=a%20"],
    ["one, no item", base + L.one],
    ["one, item=a&item=b", base + L.one + "&item=zz&item=b"],
    ["one, item=''", base + L.one + "&item="],
  ]) { await p.goto(url, { waitUntil: "networkidle", timeout: 90000 }); console.log(label.padEnd(22), await state()); }
  // whitespace ref
  await p.goto(base + L.ws + "&item=a", { waitUntil: "networkidle" }); await p.waitForTimeout(2000);
  const reqs = []; await p.route("**/api/atp/prepare-creation", async r => { reqs.push(r.request().postData()); await r.fulfill({ status: 400, contentType: "application/json", body: JSON.stringify({ error: { message: "stub" } }) }); });
  await p.click("[data-testid=prepare]"); await p.waitForTimeout(1500);
  console.log("ws objectRef: prepare requests sent:", reqs.length, "| page says:", (await p.innerText("main")).match(/The terms no longer match[^|\n]*/)?.[0]);
  await b.close();
})();
