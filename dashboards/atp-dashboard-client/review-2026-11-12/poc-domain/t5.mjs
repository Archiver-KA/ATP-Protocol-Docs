import * as L from "./lib.mjs";
const { O, V, sign, offer } = L;
const s = await sign(offer());
for (const [label, sig] of [["valid+1 byte", s.signature + "00"], ["valid+32 bytes", s.signature + "ab".repeat(32)], ["upper-case hex", "0x" + s.signature.slice(2).toUpperCase()], ["v=0x1b->0x1d", s.signature.slice(0,130)+"1d"]]) {
  const r = await V.verifySignedOffer({ offer: s.offer, signature: sig }, { client: null, now: L.NOW });
  console.log(label.padEnd(16), r.ok, r.ok ? "" : r.code);
}
// expiry with now override
const r = await V.verifySignedOffer(s, { client: null, now: s.offer.validUntil });
console.log("at validUntil:", r.ok, r.ok?"":r.code);
const r2 = await V.verifySignedOffer(s, { client: null, now: s.offer.validUntil-1 });
console.log("one second before:", r2.ok);
// chain/network mismatch
const o3 = offer({ chainId: 56 }); const s3 = await sign(o3);
console.log("chainId 56:", (await V.verifySignedOffer(s3, { client: null, now: L.NOW })).code);
const o4 = offer({ networkId: "bsc-mainnet", chainId: 56 }); const s4 = await sign(o4);
console.log("bsc-mainnet:", (await V.verifySignedOffer(s4, { client: null, now: L.NOW })).code);
const o5 = offer({ settlementToken: L.SIN }); const s5 = await sign(o5);
console.log("SIN token:", (await V.verifySignedOffer(s5, { client: null, now: L.NOW })).code);
// signature signed for chain 56 domain but offer says 97
const o6 = offer(); const td = O.offerTypedData(o6); td.domain.chainId = 56;
const sig6 = await L.key.signTypedData({ domain: td.domain, types: td.types, primaryType: td.primaryType, message: td.message });
console.log("cross-chain sig:", (await V.verifySignedOffer({ offer: o6, signature: sig6 }, { client: null, now: L.NOW })).code);
// domain version 1 / different name
const td7 = O.offerTypedData(o6); td7.domain.version = "1";
const sig7 = await L.key.signTypedData({ domain: td7.domain, types: td7.types, primaryType: td7.primaryType, message: td7.message });
console.log("version-1 domain sig:", (await V.verifySignedOffer({ offer: o6, signature: sig7 }, { client: null, now: L.NOW })).code);
// NaN / floats / exponents via link
const mk = (patch) => { const raw = JSON.parse(JSON.stringify(s)); patch(raw); return Buffer.from(JSON.stringify(raw).replace(/"__E__"/g,"1e3")).toString("base64url"); };
for (const [l, f] of [["chainId 97.0", r=>{}], ["validUntil float", r=>{ r.offer.validUntil = r.offer.validUntil + 0.5; }], ["negative exec", r=>{ r.offer.items[0].executionDuration = -1; }], ["grossValue exp", r=>{ r.offer.items[0].grossValue = "1e7"; }], ["grossValue leading zero", r=>{ r.offer.items[0].grossValue = "010000000"; }], ["grossValue +", r=>{ r.offer.items[0].grossValue = "+10000000"; }], ["__proto__", r=>{ r.__proto__x = 1; }]]) {
  const res = await V.verifySignedOffer(mk(f), { client: null, now: L.NOW }); console.log(l.padEnd(24), res.ok, res.ok?"":res.code);
}
