import { readSineraConfig } from "/home/user/atp-dashboard-client/src/lib/sinera/config.ts";
const cases = ["http://127.0.0.1:4010","http://localhost:4010","http://[::1]:4010","http://localhost.evil.com","http://localhost:80@evil.com","http://127.0.0.1.evil.com","http://LOCALHOST:4010","http://localhost./","http://127.1:4010","http://0x7f.1:4010","http://2130706433:4010","http://localhost%2eevil.com","https://localhost.evil.com","http://127.0.0.1:4010/v1","http://127.0.0.1:4010//","http://lоcalhost:4010"];
for (const nodeEnv of ["development","production"]) {
  process.env.NODE_ENV = nodeEnv;
  process.env.NEXT_PUBLIC_PRIVY_APP_ID = "x"; process.env.NEXT_PUBLIC_SINERA_DEV_AUTH = "stub";
  for (const c of cases) { process.env.NEXT_PUBLIC_SINERA_API_BASE_URL = c; const r = readSineraConfig(); console.log(nodeEnv.padEnd(11), c.padEnd(30), r.status, r.status==="ready" ? `devAuth=${r.devAuth} base=${r.apiBase}` : ""); }
}
