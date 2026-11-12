const base = JSON.parse(require("fs").readFileSync(process.argv[2] + "/prep-body.json"));
const fin = JSON.parse(require("fs").readFileSync(process.argv[2] + "/fin-body.json"));
const A = "0x70997970c51812dc3a010c7d01b50e0d17dc79c8";
const cases = [];
const P = (name, mut) => { const b = JSON.parse(JSON.stringify(base)); mut(b); cases.push(["prepare-creation", name, b]); };
P("grossValue 2^256", b => b.grossValue = (2n ** 256n).toString());
P("grossValue 2^256-1", b => b.grossValue = (2n ** 256n - 1n).toString());
P("intentDeadline 2^64", b => b.intentDeadline = (2n ** 64n).toString());
P("intentDeadline 2^256-1", b => b.intentDeadline = (2n ** 256n - 1n).toString());
P("quantity huge + disposition", b => { b.quantity = (2n ** 255n).toString(); b.assetReleaseDisposition = "BURN"; });
P("float gross", b => b.grossValue = 1.5);
P("neg gross", b => b.grossValue = -1);
P("objectRef 256 unicode", b => b.objectRef = "é".repeat(256));
P("objectRef lone surrogate", b => b.objectRef = "\ud800");
P("networkId weird", b => b.networkId = "__proto__");
P("networkId upper", b => b.networkId = "BSC-TESTNET");
P("timePolicy 10y", b => b.timePolicy.executionDuration = 315360000);
P("timePolicy overflow str", b => b.timePolicy.executionDuration = "18446744073709551616");
P("settlementToken random", b => b.settlementToken = "0x1111111111111111111111111111111111111111");
P("settlementToken checksum bad", b => b.settlementToken = "0x8800279B4a5528628ef069698169c58b89377809");
P("rootSeller zero", b => b.rootSeller = "0x0000000000000000000000000000000000000000");
const F = (name, mut) => { const b = JSON.parse(JSON.stringify(fin)); mut(b); cases.push(["finalize-creation", name, b]); };
F("draft.intent missing", b => delete b.draft.intent);
F("draft.intent string", b => b.draft.intent = "x");
F("intent.grossValue huge", b => b.draft.intent.grossValue = "1" + "0".repeat(4000));
F("intent.payer other", b => b.draft.intent.payer = "0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc");
F("signatures 4096B", b => b.signatures = { buyerSignature: "0x" + "ab".repeat(4096) });
F("signatures 4097B", b => b.signatures = { buyerSignature: "0x" + "ab".repeat(4097) });
F("signatures odd", b => b.signatures = { buyerSignature: "0xabc" });
F("proto in draft", b => b.draft.__proto__ = {});
F("intent proto key", b => Object.defineProperty(b.draft.intent, "__proto__", { value: 1, enumerable: true }));
(async () => {
  for (const [route, name, body] of cases) {
    const r = await fetch("http://127.0.0.1:3201/api/atp/" + route, { method: "POST", headers: { "content-type": "application/json", cookie: "atp-scope=" + A }, body: JSON.stringify(body) });
    const t = await r.text(); let j; try { j = JSON.parse(t); } catch {}
    console.log(String(r.status).padEnd(4), route.padEnd(18), name.padEnd(30), (j && (j.error ? j.error.code + " " + (j.error.field || "") + " " + j.error.message.slice(0, 110) : j.status)) || t.slice(0, 100));
  }
})();
