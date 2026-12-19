import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { createDevServer } from "../dev-server.mjs";

async function listen(server) {
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  return server.address().port;
}

async function close(server) {
  server.closeAllConnections?.();
  await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
}

test("the page and every browser module are served with matching content types", async () => {
  const server = createDevServer();
  const port = await listen(server);
  try {
    const base = `http://127.0.0.1:${port}`;
    const page = await fetch(base);
    assert.equal(page.status, 200);
    const html = await page.text();
    assert.match(html, /오피스챗봇/);
    assert.match(html, /메일은 최종 확인 후에만 발송/);
    for (const [url, mime] of [
      ["/assets/styles.css", "text/css"],
      ["/assets/main.js", "text/javascript"],
      ["/assets/services/api.js", "text/javascript"],
      ["/assets/components/messages.js", "text/javascript"],
    ]) {
      const response = await fetch(base + url);
      assert.equal(response.status, 200);
      assert.ok(response.headers.get("content-type").startsWith(mime));
    }
  } finally { await close(server); }
});

test("private files and traversal paths are not exposed", async () => {
  const server = createDevServer();
  const port = await listen(server);
  try {
    for (const url of ["/.env", "/package.json", "/assets/../../backend/app/core/config.py"]) {
      const response = await fetch(`http://127.0.0.1:${port}` + url);
      assert.equal(response.status, 404);
    }
  } finally { await close(server); }
});

test("the proxy preserves a backend failure and the submitted JSON body", async () => {
  let observed;
  const backend = createServer(async (request, response) => {
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    observed = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    response.writeHead(501, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ error: { code: "FEATURE_NOT_IMPLEMENTED", message: "업무 연결 대기" } }));
  });
  const backendPort = await listen(backend);
  const server = createDevServer({ backendPort });
  const port = await listen(server);
  try {
    const response = await fetch(`http://127.0.0.1:${port}/api/requests`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "연차신청서 작성" }),
    });
    assert.equal(response.status, 501);
    assert.equal((await response.json()).error.code, "FEATURE_NOT_IMPLEMENTED");
    assert.deepEqual(observed, { text: "연차신청서 작성" });
  } finally { await close(server); await close(backend); }
});

test("an unavailable backend returns an explicit 503 instead of fake success", async () => {
  const temporary = createServer();
  const backendPort = await listen(temporary);
  await close(temporary);
  const server = createDevServer({ backendPort });
  const port = await listen(server);
  try {
    const response = await fetch(`http://127.0.0.1:${port}/api/health`);
    assert.equal(response.status, 503);
    assert.equal((await response.json()).error.code, "BACKEND_UNAVAILABLE");
  } finally { await close(server); }
});
