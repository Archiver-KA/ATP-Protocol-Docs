const path = require("path"); const { execSync } = require("child_process");
const { chromium } = require(path.join(execSync("npm root -g").toString().trim(), "playwright"));
const S = __dirname; // the directory these scripts are in
const BASE = process.argv[2]; const MODE = process.argv[3] || "send";
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1300, height: 1000 } });
  await ctx.addInitScript({ path: S + "/mock-wallet.js" });
  await ctx.addCookies([{ name: "atp-network", value: "bsc-testnet", url: BASE }]);
  const page = await ctx.newPage();
  page.on("pageerror", e => console.log("pageerror", e.message.slice(0, 200)));
  await page.goto(BASE + "/delegations/new", { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);
  console.log("title:", await page.locator("h1,h2").first().innerText().catch(()=>"?"));
  await page.screenshot({ path: S + `/s1-${MODE}.png` });
  console.log("body snippet:", (await page.locator("main").innerText()).slice(0, 400).replace(/\n+/g, " | "));
  await browser.close();
})();
