import { compileAtp } from "../src/scripts/verify-compile.mjs";
import { generatePrivateKey, privateKeyToAccount } from "../src/node_modules/viem/_esm/accounts/index.js";
process.chdir(new URL("../src", import.meta.url).pathname);
export const c = compileAtp(["src/components/write/format.ts","src/lib/atp/format.ts","src/lib/atp/fixtures/real.ts","src/lib/atp/chain/rpc.ts","src/lib/atp/ledger-mode.ts","src/lib/atp/networks.ts","src/lib/caem/catalogue.ts","src/lib/caem/offer.ts","src/lib/caem/describe.ts","src/lib/caem/verify.ts","src/lib/caem/store.ts"]);
export const O = await c.load("lib/caem/offer.js");
export const cat = await c.load("lib/caem/catalogue.js");
export const V = await c.load("lib/caem/verify.js");
export const key = privateKeyToAccount(generatePrivateKey());
export const USDT = "0x" + "0".repeat(40); // replaced below
const R = await c.load("lib/atp/fixtures/real.js");
export const dep = R.DEPLOYMENTS.find(d=>d.id===R.NETWORKS.find(n=>n.id==="bsc-testnet").activeDeploymentId);
export const TOK = dep.tokens.filter(t=>t.feeClass==="SUPPORTED_STABLECOIN").map(t=>t.address.toLowerCase());
export const SIN = dep.tokens.find(t=>t.symbol==="SIN")?.address.toLowerCase();
export const NOW = Math.floor(Date.now()/1000);
const rand32 = () => "0x" + [...crypto.getRandomValues(new Uint8Array(32))].map((b) => b.toString(16).padStart(2, "0")).join("");
export { rand32 };
export function offer(over = {}) {
  const t = cat.getTemplate("blank");
  return { v: 2, id: rand32(), networkId: "bsc-testnet", chainId: 97, template: cat.templateRef(t), timeProfile: "", title: "Logo design", description: "d", seller: key.address.toLowerCase(), settlementToken: TOK[0],
    items: [{ id: "item-1", title: "Logo", objectRef: "ref-1", quantity: "1", unit: "piece", grossValue: "10000000", executionDuration: 86400 }],
    completionMode: "ROOT_ONLY", windows: { acceptanceWindow: 3600, reacceptanceWindow: 3600, challengeWindow: 3600 }, dispute: { openingMode: "DISABLED" }, validUntil: NOW + 30*86400, ...over };
}
export async function sign(o, acct = key) { const td = O.offerTypedData(o); return { offer: o, signature: await acct.signTypedData({ domain: td.domain, types: td.types, primaryType: td.primaryType, message: td.message }) }; }
export const enc = (obj) => Buffer.from(JSON.stringify(obj)).toString("base64url");
