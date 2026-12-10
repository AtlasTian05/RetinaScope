import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import { stripVTControlCharacters } from "node:util";

test("runner refuses an unrelated API before starting browser tests or writing data", async () => {
  const requests = [];
  const server = createServer((req, res) => {
    requests.push([req.method, req.url]);
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ token: "wrong", disposable: true }));
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  try {
    const child = spawn(
      process.execPath,
      [fileURLToPath(new URL("./e2e.mjs", import.meta.url))],
      {
        env: {
          ...process.env,
          RETINASCOPE_E2E_API: `http://127.0.0.1:${server.address().port}`,
          RETINASCOPE_E2E_TOKEN: "expected",
        },
        stdio: ["ignore", "pipe", "pipe"],
      },
    );
    let output = "";
    child.stdout.on("data", (data) => (output += data));
    child.stderr.on("data", (data) => (output += data));
    const code = await new Promise((ok, fail) => {
      child.once("exit", ok);
      child.once("error", fail);
    });
    assert.equal(code, 1);
    assert.match(output, /mismatched disposable identity/);
    assert.deepEqual(requests, [["GET", "/api/v1/__e2e__"]]);
  } finally {
    await new Promise((ok) => server.close(ok));
  }
});

test("interruption stops the owned Vite process without stopping an external verified test API", async () => {
  const server = createServer((req, res) => {
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ token: "owned-test", disposable: true }));
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const child = spawn(
    process.execPath,
    [fileURLToPath(new URL("./e2e.mjs", import.meta.url))],
    {
      env: {
        ...process.env,
        RETINASCOPE_E2E_API: `http://127.0.0.1:${server.address().port}`,
        RETINASCOPE_E2E_TOKEN: "owned-test",
        FORCE_COLOR: "1",
      },
      stdio: ["ignore", "pipe", "pipe"],
    },
  );
  let address,
    output = "",
    interrupted = false;
  const timer = setTimeout(() => child.kill("SIGTERM"), 15000);
  try {
    child.stdout.on("data", (data) => {
      output += data;
      const match = stripVTControlCharacters(output).match(
        /Local:\s+(http:\/\/127\.0\.0\.1:\d+)\//,
      );
      if (match && !interrupted) {
        address = match[1];
        interrupted = true;
        child.kill("SIGTERM");
      }
    });
    child.stderr.on("data", (data) => (output += data));
    await new Promise((ok, fail) => {
      child.once("exit", ok);
      child.once("error", fail);
    });
    assert.ok(interrupted, output);
    await assert.rejects(fetch(address, { signal: AbortSignal.timeout(1000) }));
    assert.equal(
      (await fetch(`http://127.0.0.1:${server.address().port}`)).status,
      200,
    );
  } finally {
    clearTimeout(timer);
    child.kill("SIGTERM");
    await new Promise((ok) => server.close(ok));
  }
});
