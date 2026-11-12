// Session flow on the send-enabled instance: reach Send, go back to Terms, change the cap, use browser Back -> Send shows the OLD prepared tx.
const path = require("path"); const { execSync } = require("child_process");
const { chromium } = require(path.join(execSync("npm root -g").toString().trim(), "playwright"));
const { decodeAbiParameters } = (() => { try { return require("/home/user/atp-dashboard-client/node_modules/viem"); } catch { return {}; } })();
const S = __dirname; // the directory these scripts are in
const BASE = process.argv[2];
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1300, height: 1100 } });
  await ctx.addInitScript({ path: S + "/mock-wallet.js" });
  const page = await ctx.newPage();
  const preps = [];
  page.on("response", async r => { if (r.url().endsWith("/api/atp/prepare-session")) { try { const j = await r.json(); preps.push({ cap: j.terms && j.terms.maxPerAtom, data: j.transaction && j.transaction.data }); } catch {} } });
  await page.goto(BASE + "/delegations/new", { waitUntil: "networkidle" });
  await page.waitForSelector("#delegate", { timeout: 20000 });
  await page.fill("#delegate", "0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc");
  await page.fill("#maxPerAtom", "2");
  await page.click('[data-testid="prepare"]');
  await page.waitForSelector('[data-testid="review-continue"]', { timeout: 60000 });
  await page.click('[data-testid="review-continue"]');
  await page.waitForSelector('[data-testid="simulate-continue"]', { timeout: 20000 });
  await page.click('[data-testid="simulate-continue"]');
  await page.waitForSelector('[data-testid="send-step"]', { timeout: 20000 });
  console.log("reached send; hash =", await page.evaluate(() => location.hash), " first prepare maxPerAtom =", preps[0] && preps[0].cap);
  // go back to Terms through the stepper and change the cap to 1
  await page.evaluate(() => history.back()); await page.waitForTimeout(500); await page.evaluate(() => history.back()); await page.waitForTimeout(500); await page.evaluate(() => history.back()); await page.waitForTimeout(500);
  console.log("after 3x back, hash =", await page.evaluate(() => location.hash));
  await page.waitForSelector("#maxPerAtom");
  await page.fill("#maxPerAtom", "1");
  console.log("terms form now shows maxPerAtom =", await page.inputValue("#maxPerAtom"), "(no new prepare call yet; prepare calls so far:", preps.length + ")");
  await page.evaluate(() => history.forward()); await page.waitForTimeout(500); await page.evaluate(() => history.forward()); await page.waitForTimeout(500); await page.evaluate(() => history.forward()); await page.waitForTimeout(800);
  console.log("after forward, hash =", await page.evaluate(() => location.hash), " send-step visible:", await page.locator('[data-testid="send-step"]').count());
  await page.click('[data-testid="send-open"]'); await page.click('[data-testid="send-confirm-button"]');
  await page.waitForTimeout(1500);
  const sent = await page.evaluate(() => window.__sent);
  console.log("eth_sendTransaction captured:", sent.length, JSON.stringify(sent[0] && Object.keys(sent[0].params[0])), "chainAtSend", sent[0] && sent[0].chainAtSend);
  console.log("sent.data == data prepared with maxPerAtom=2 :", sent[0] && sent[0].params[0].data === preps[0].data, "| prepare calls total:", preps.length);
  console.log("tx params (data truncated):", JSON.stringify(sent[0] && { ...sent[0].params[0], data: sent[0].params[0].data.slice(0, 18) + "..." }));
  await page.screenshot({ path: S + "/stale.png" });
  await browser.close();
})().catch(e => { console.log("ERR", e.message.slice(0, 400)); process.exit(1); });
