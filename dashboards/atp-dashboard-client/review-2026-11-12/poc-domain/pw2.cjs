const { chromium, viemAcct, wallet } = require("./pwlib.cjs");
const fs = require("fs");
(async () => {
  const { a } = await viemAcct();
  const buyer = a.privateKeyToAccount(a.generatePrivateKey());
  const { link } = JSON.parse(fs.readFileSync("evil.json"));
  const b = await chromium.launch(); const ctx = await b.newContext(); const cap = [];
  await wallet(ctx, { account: buyer, captured: cap });
  const p = await ctx.newPage();
  const posts = []; p.on("request", r => { if (r.method() === "POST" && r.url().includes("/api/atp")) posts.push([r.url(), r.postData()]); });
  await p.route("**/api/atp/prepare-creation", async r => { posts.push(["PREPARE", r.request().postData()]); await r.fulfill({ status: 400, contentType: "application/json", body: JSON.stringify({ error: { message: "stub", field: "objectRef" } }) }); });
  await p.goto("http://127.0.0.1:3300/atoms/new?o=" + link + "&item=item-2", { waitUntil: "networkidle", timeout: 90000 });
  await p.waitForTimeout(2500);
  console.log((await p.innerText("main")).replace(/\n+/g, " | ").slice(0, 1500));
  await p.screenshot({ path: "checkout.png", fullPage: true });
  console.log("pwn", await p.evaluate(() => window.__pwn));
  if (await p.locator("[data-testid=prepare]").count()) { await p.click("[data-testid=prepare]"); await p.waitForTimeout(1500); console.log("posts", posts); }
  await b.close();
})();
