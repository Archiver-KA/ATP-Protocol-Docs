const { chromium, viemAcct, wallet } = require("./pwlib.cjs");
const L = require("./links2.json");
const fs = require("fs");
(async () => {
  const { a } = await viemAcct();
  const me = a.privateKeyToAccount(a.generatePrivateKey());
  const b = await chromium.launch(); const ctx = await b.newContext(); const cap = [];
  await wallet(ctx, { account: me, captured: cap });
  const p = await ctx.newPage();
  const errs = []; p.on("pageerror", e => errs.push(String(e).slice(0, 120)));
  const key = `atp-domain-offers:v2:bsc-testnet:${me.address.toLowerCase()}`;
  const signed = JSON.parse(Buffer.from(L.one, "base64url"));
  const id = "0x" + "a1".repeat(32);
  const good = { id, status: "draft", templateId: "blank", form: { title: "ok", token: "", items: [], }, createdAt: 1, updatedAt: 2 };
  const fakeActive = { id: "0x" + "b2".repeat(32), status: "active", templateId: "blank", offer: { ...signed.offer, seller: me.address.toLowerCase(), title: "FAKE ACTIVE" }, signature: "0x" + "11".repeat(65), createdAt: 1, updatedAt: 3, activatedAt: 3 };
  const cases = {
    "valid draft + fake-signature active": [good, fakeActive],
    "draft with form.items=[null]": [good, { ...good, id: "0x" + "c3".repeat(32), form: { items: [null] } }],
    "draft with form.token=5": [good, { ...good, id: "0x" + "c4".repeat(32), form: { items: [], token: 5 } }],
    "draft with item.price=7 included": [good, { ...good, id: "0x" + "c5".repeat(32), form: { items: [{ included: true, price: 7 }], token: "0x8800279b4a5528628ef069698169c58b89377809" } }],
  };
  for (const [label, recs] of Object.entries(cases)) {
    await p.goto("http://127.0.0.1:3300/domains?tab=drafts", { waitUntil: "domcontentloaded" });
    await p.evaluate(([k, v]) => localStorage.setItem(k, JSON.stringify({ v: 2, records: v })), [key, recs]);
    errs.length = 0;
    for (const tab of ["drafts", "active"]) {
      await p.goto("http://127.0.0.1:3300/domains?tab=" + tab, { waitUntil: "networkidle", timeout: 90000 }); await p.waitForTimeout(2000);
      const txt = (await p.innerText("body")).replace(/\n+/g, " | ");
      const crashed = /Something went wrong|Application error|error/i.test(txt.slice(0, 600)) || (await p.locator("[data-testid=storage-notice]").count()) === 0;
      console.log(label.padEnd(40), tab, "crashed:", crashed, "| fake active listed:", /FAKE ACTIVE/.test(txt), "| embed btn:", await p.getByRole("button", { name: /embed/i }).count(), "| errs:", errs.slice(0, 1));
    }
  }
  await p.screenshot({ path: "domains.png" });
  await b.close();
})();
