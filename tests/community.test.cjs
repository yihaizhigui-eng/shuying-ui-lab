const test = require("node:test");
const assert = require("node:assert/strict");
const http = require("node:http");
const { once } = require("node:events");
const { spawn } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const path = require("node:path");

async function listen(server) {
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  return server.address().port;
}

test("本机开发服务和模型设置", { timeout: 20000 }, async t => {
  const secret = randomUUID();
  let received = false;
  const model = http.createServer((req, res) => {
    received = req.url === "/v1/models" && req.headers.authorization === "Bearer " + secret;
    res.writeHead(received ? 200 : 400, {"Content-Type": "application/json"});
    res.end(JSON.stringify({data: [{id: "local-model"}]}));
  });
  const modelPort = await listen(model);
  t.after(() => { model.closeAllConnections(); model.close(); });
  const probe = http.createServer();
  const port = await listen(probe);
  await new Promise(resolve => probe.close(resolve));
  const child = spawn(process.execPath, ["server.js"], {
    cwd: path.join(__dirname, ".."), env: {...process.env, PORT: String(port)}, stdio: ["ignore", "pipe", "inherit"]
  });
  t.after(() => { child.kill(); });
  await Promise.race([once(child.stdout, "data"), once(child, "exit").then(() => { throw Error("开发服务已退出"); })]);
  const base = "http://127.0.0.1:" + port;
  const post = (url, input) => fetch(base + url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(input)});
  assert.equal((await fetch(base + "/api/bootstrap")).status, 200);
  assert.equal((await fetch(base + "/server.js")).status, 404);
  assert.equal((await fetch(base + "/api/account-settings", { headers: { Origin: "https://example.invalid" } })).status, 403);
  const settings = { apiBaseUrl: "http://127.0.0.1:" + modelPort + "/v1", apiKey: secret, recognitionModel: "local-model" };
  assert.equal((await post("/api/settings/test-api", settings)).status, 200);
  assert.equal(received, true);
  const saved = await post("/api/account-settings", {settings});
  assert.equal(saved.status, 200);
  assert.equal((await saved.text()).includes(secret), false);
  const data = await (await fetch(base + "/api/account-settings")).json();
  assert.equal(data.settings.apiKeySaved, true);
  assert.equal(Object.hasOwn(data.settings, "apiKey"), false);
  assert.equal((await post("/api/account-settings", {settings:{apiBaseUrl: settings.apiBaseUrl + "/different"}})).status, 400);
  assert.equal((await post("/api/account-settings", {settings:{...settings, apiBaseUrl:"http://example.invalid/v1"}})).status, 400);
});
