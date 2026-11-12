const { chromium } = require(require("child_process").execSync("npm root -g").toString().trim() + "/playwright");
const fs = require("fs");
const { link } = JSON.parse(fs.readFileSync("evil.json"));
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext();
  const p = await ctx.newPage();
  const dialogs = []; p.on("dialog", d => { dialogs.push(d.message()); d.dismiss(); });
  const cookies0 = (await ctx.cookies()).length;
  await p.goto("http://127.0.0.1:3300/embed/offer?o=" + link, { waitUntil: "networkidle" });
  console.log("pwn:", await p.evaluate(() => window.__pwn), "dialogs", dialogs);
  console.log("injected img/script/b/style:", await p.evaluate(() => [document.querySelectorAll("img[src=x]").length, document.querySelectorAll("main script").length, document.querySelectorAll("b").length, [...document.querySelectorAll("style")].filter(s=>s.textContent.includes("display:none")).length]));
  console.log("cookies after card:", (await ctx.cookies()).length - cookies0, "localStorage keys:", await p.evaluate(()=>Object.keys(localStorage)));
  console.log("links:", await p.evaluate(() => [...document.querySelectorAll("a")].map(a => [a.target, a.rel, a.getAttribute("href").slice(0,40)+"...&"+a.getAttribute("href").split("&item=")[1]])));
  await p.screenshot({ path: "card-evil.png", fullPage: true });
  console.log("card text:", (await p.innerText("main")).replace(/\n+/g," | ").slice(0,500));
  // framed by hostile page on another origin
  const h = await ctx.newPage();
  const reqs = []; ctx.on("request", r => { if (r.url().includes("/atoms/new")) reqs.push([r.url().slice(0,60), r.headers()["referer"]]); });
  await h.goto("http://127.0.0.1:8080/?o=" + link, { waitUntil: "networkidle" });
  await h.waitForTimeout(1500);
  const frames = h.frames().map(f => [f.url().slice(0, 70)]);
  console.log("frames:", frames);
  const cardFrame = h.frames().find(f => f.url().includes("/embed/offer"));
  console.log("card frame loaded:", !!cardFrame && (await cardFrame.locator("[data-testid=offer-card]").count()));
  const coFrame = h.frames().find(f => f.url().includes("/atoms/new"));
  console.log("checkout frame url:", coFrame && coFrame.url().slice(0,60), "body:", coFrame && (await coFrame.evaluate(() => document.body.innerText.slice(0,80))));
  // click pay in frame; first item button
  const [pop] = await Promise.all([ctx.waitForEvent("page"), cardFrame.locator("[data-testid=pay-with-atp]").first().click()]);
  await pop.waitForLoadState("domcontentloaded");
  console.log("popup url:", pop.url().slice(0, 80), "opener:", await pop.evaluate(() => String(window.opener)), "referrer:", JSON.stringify(await pop.evaluate(()=>document.referrer)));
  console.log("requests to /atoms/new with referer:", reqs.slice(0,3));
  await b.close();
})();
