import * as L from "./lib.mjs";
const base = "http://127.0.0.1:3300/embed/offer?o=";
async function card(label, o) {
  const signed = await L.sign(o);
  const html = await (await fetch(base + L.O.encodeSignedOffer(signed))).text();
  const kind = /offer-unavailable|offer-card/.exec(html)?.[0];
  const pay = (html.match(/data-testid="pay-with-atp"/g) ?? []).length;
  const reason = /offer-unavailable[\s\S]*?<[^>]*data-slot="card-description"[^>]*>([^<]*)/.exec(html)?.[1] ?? "";
  console.log(label.padEnd(34), kind, "| pay buttons:", pay, reason ? "| " + reason.slice(0, 110) : "");
}
const item = (ref, title = "Logo") => [{ id: "item-1", title, objectRef: ref, quantity: "1", unit: "piece", grossValue: "10000000", executionDuration: 86400 }];
await card("control: clean reference", L.offer({ items: item("ref-1") }));
await card("reference with spaces around", L.offer({ items: item(" ref with spaces ") }));
await card("title with a reordering char", L.offer({ title: "‮evil‬ Pay 1 USDC to Acme" }));
await card("item title with zero-width", L.offer({ items: item("ref-2", "Lo​go") }));
await card("price above 256 bits", L.offer({ items: [{ ...item("ref-3")[0], grossValue: "9".repeat(78) }] }));
