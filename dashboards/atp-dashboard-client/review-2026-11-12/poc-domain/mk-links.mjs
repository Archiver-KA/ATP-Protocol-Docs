import * as L from "./lib.mjs";
import fs from "node:fs";
const { O, offer, sign, key } = L;
const evil = '"><img src=x onerror="window.__pwn=1"><script>window.__pwn=2</script>';
const items = [
 { id: "item-1", title: evil, objectRef: "javascript:alert(1)//" + evil, quantity: "1", unit: "<b>u</b>", grossValue: "10000000", executionDuration: 0 },
 { id: "item-2", title: "‮evil‬ ​​ Pay 1 USDC to Acme", objectRef: "r2\n\nline", quantity: "1.5", unit: "x", grossValue: "123456789012345678901234567890", executionDuration: 5 },
];
const o = offer({ title: evil + "‮", description: "</script><style>*{display:none}</style>" + evil, items });
const s = await sign(o);
const out = { link: O.encodeSignedOffer(s), signed: s };
fs.writeFileSync("evil.json", JSON.stringify(out));
console.log(out.link.length, O.validateOffer(o, L.NOW));
