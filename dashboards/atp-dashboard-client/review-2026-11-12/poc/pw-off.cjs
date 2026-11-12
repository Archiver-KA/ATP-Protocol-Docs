// Send switch OFF instance: walk both wizards as far as they go; assert no send button, no eth_sendTransaction ever requested.
const path = require("path"); const { execSync } = require("child_process");
const { chromium } = require(path.join(execSync("npm root -g").toString().trim(), "playwright"));
const S = __dirname; // the directory these scripts are in
const BASE = process.argv[2];
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1300, height: 1100 } });
  await ctx.addInitScript({ path: S + "/mock-wallet.js" });
  const page = await ctx.newPage();
  // --- session flow
  await page.goto(BASE + "/delegations/new", { waitUntil: "networkidle" });
  await page.waitForSelector("#delegate", { timeout: 20000 });
  await page.fill("#delegate", "0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc");
  await page.click('[data-testid="prepare"]');
  await page.waitForSelector('[data-testid="review-continue"]', { timeout: 60000 });
  await page.click('[data-testid="review-continue"]');
  await page.click('[data-testid="simulate-continue"]');
  await page.waitForSelector('[data-testid="export-step"]', { timeout: 20000 });
  console.log("SESSION: export-step", await page.locator('[data-testid="export-step"]').count(), "| send-open", await page.locator('[data-testid="send-open"]').count(), "| stepper:", (await page.locator("ol").first().innerText()).replace(/\n+/g, " "));
  // --- atom flow: reach approve step
  await page.goto(BASE + "/atoms/new", { waitUntil: "networkidle" });
  await page.waitForSelector("#counterparty", { timeout: 20000 });
  await page.fill("#counterparty", "0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc");
  await page.fill("#amount", "1");
  await page.fill("#objectRef", "order-77");
  await page.click('[data-testid="prepare"]');
  await page.waitForTimeout(8000);
  console.log("ATOM after prepare: hash", await page.evaluate(() => location.hash), "| errors:", (await page.locator('[data-testid="prepare-error"]').allInnerTexts()).join("|").slice(0, 200));
  for (let i = 0; i < 4; i++) {
    const cont = page.locator('[data-testid="review-continue"], [data-testid="sign-continue"], [data-testid="simulate-continue"]');
    if (await cont.count()) { await cont.first().click().catch(() => {}); await page.waitForTimeout(1500); }
  }
  console.log("ATOM hash now", await page.evaluate(() => location.hash), "| approve-step", await page.locator('[data-testid="approve-step"]').count(), "| export-step", await page.locator('[data-testid="export-step"]').count(), "| send-open", await page.locator('[data-testid="send-open"]').count());
  await page.screenshot({ path: S + "/off-atom.png" });
  const calls = await page.evaluate(() => window.__calls);
  console.log("wallet methods requested:", JSON.stringify([...new Set(calls)]), "| eth_sendTransaction count:", calls.filter(c => c === "eth_sendTransaction").length);
  await browser.close();
})().catch(e => { console.log("ERR", e.message.slice(0, 400)); process.exit(1); });
