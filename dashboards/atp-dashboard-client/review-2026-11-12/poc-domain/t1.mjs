import * as L from "./lib.mjs";
const { O, V, sign, offer, enc, TOK, SIN, key } = L;
console.log("tokens", TOK, "SIN", SIN);
const s = await sign(offer());
const link = O.encodeSignedOffer(s);
console.log("link len", link.length);
const base = "http://127.0.0.1:3300/embed/offer?o=";
const r = await fetch(base + link); const html = await r.text();
console.log(r.status, html.includes("Signature verified"), html.includes("offer-card"));
// 1. lone surrogate equivalence
const o2 = offer({ title: "Logo �" });
const s2 = await sign(o2);
const raw = JSON.parse(Buffer.from(O.encodeSignedOffer(s2),"base64url").toString());
let txt = JSON.stringify(raw).replace("�", "\\ud800"); 
const l2 = Buffer.from(txt).toString("base64url");
const dec = O.decodeSignedOffer(l2);
console.log("surrogate decoded title code:", dec && dec.offer.title.charCodeAt(5).toString(16));
const v = await V.verifySignedOffer(l2, { client: null });
console.log("verify lone-surrogate variant:", v.ok, v.ok ? "" : v.reason);
// 2. signature variants: high-s
const sig = s.signature; 
const N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141n;
const rr = sig.slice(0,66), ss = BigInt("0x"+sig.slice(66,130)), vv = parseInt(sig.slice(130),16);
const hs = "0x" + sig.slice(2,66) + (N-ss).toString(16).padStart(64,"0") + (vv===27?"1c":"1b");
const v2 = await V.verifySignedOffer({ offer: s.offer, signature: hs }, { client: null, now: L.NOW });
console.log("high-s variant verifies:", v2.ok, v2.ok?"":v2.reason);
// compact 64-byte EIP-2098
const yParity = (vv===28)?1:0; const sBuf = BigInt("0x"+sig.slice(66,130)); const compactS = (BigInt(yParity)<<255n) | sBuf;
const compact = "0x"+sig.slice(2,66)+compactS.toString(16).padStart(64,"0");
const v3 = await V.verifySignedOffer({ offer: s.offer, signature: compact }, { client: null, now: L.NOW });
console.log("compact verifies:", v3.ok, v3.ok?"":v3.reason);
// v as 0/1
const v01 = sig.slice(0,130)+(vv===27?"00":"01");
const v4 = await V.verifySignedOffer({ offer: s.offer, signature: v01 }, { client: null, now: L.NOW });
console.log("v=0/1 verifies:", v4.ok, v4.ok?"":v4.reason);
// uppercase seller / id
const v5 = await V.verifySignedOffer(enc({ offer: { ...s.offer, seller: s.offer.seller.toUpperCase().replace("0X","0x"), id: s.offer.id.toUpperCase().replace("0X","0x") }, signature: s.signature }), { client: null, now: L.NOW });
console.log("uppercase addr/id verifies:", v5.ok);
// dup keys: later wins in JSON.parse; signature unaffected
// huge price 78 digits
const big = "9".repeat(78);
const o6 = offer({ items: [{ ...offer().items[0], grossValue: big }] });
try { const s6 = await sign(o6); console.log("signed huge", true);} catch(e){ console.log("sign huge fails:", String(e.message).slice(0,80)); }
// price uint256 boundary
const o7 = offer({ items: [{ ...offer().items[0], grossValue: (2n**256n).toString() }] });
console.log("validateOffer for 2^256:", JSON.stringify(O.validateOffer(o7, L.NOW)));
