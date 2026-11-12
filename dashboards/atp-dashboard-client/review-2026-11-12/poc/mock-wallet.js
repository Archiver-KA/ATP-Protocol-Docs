// Injected mock EIP-1193 wallet. NEVER forwards anything: eth_sendTransaction is captured only.
(() => {
  const ADDR = "0x70997970c51812dc3a010c7d01b50e0d17dc79c8";
  window.__chain = 97; window.__sent = []; window.__signed = []; window.__calls = [];
  const listeners = {};
  const provider = {
    async request({ method, params }) {
      window.__calls.push(method);
      switch (method) {
        case "eth_accounts": case "eth_requestAccounts": return [ADDR];
        case "eth_chainId": return "0x" + window.__chain.toString(16);
        case "net_version": return String(window.__chain);
        case "wallet_switchEthereumChain": window.__chain = parseInt(params[0].chainId, 16); (listeners.chainChanged||[]).forEach(f=>f("0x"+window.__chain.toString(16))); return null;
        case "eth_sendTransaction": window.__sent.push({ params, chainAtSend: window.__chain }); return "0x" + "ab".repeat(32);
        case "eth_signTypedData_v4": window.__signed.push(params); return "0x" + "11".repeat(64) + "1b";
        default: throw Object.assign(new Error("mock: unsupported " + method), { code: -32601 });
      }
    },
    on(e, f) { (listeners[e] ||= []).push(f); }, removeListener(e, f) { listeners[e] = (listeners[e]||[]).filter(x=>x!==f); },
  };
  window.ethereum = provider;
  const info = { uuid: "00000000-0000-4000-8000-000000000001", name: "MockWallet", icon: "data:image/svg+xml;base64,PHN2Zy8+", rdns: "test.mock" };
  const announce = () => window.dispatchEvent(new CustomEvent("eip6963:announceProvider", { detail: Object.freeze({ info, provider }) }));
  window.addEventListener("eip6963:requestProvider", announce); announce();
  try { localStorage.setItem("atp-wallet", JSON.stringify({ rdns: "test.mock", name: "MockWallet" })); localStorage.setItem("atp-session-pref", "wallet"); } catch {}
})();
