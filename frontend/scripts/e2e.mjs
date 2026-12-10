/** Start only owned, disposable services; never point tests at the dev database. */
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../../", import.meta.url));
const web = join(root, "frontend");
const owned = [];
const abort = new AbortController();
for (const signal of ["SIGINT", "SIGTERM"])
  process.once(signal, () => abort.abort());
async function port() {
  const s = createServer();
  await new Promise((ok, fail) => {
    s.once("error", fail);
    s.listen(0, "127.0.0.1", ok);
  });
  const value = s.address().port;
  await new Promise((ok) => s.close(ok));
  return value;
}
function start(command, args, env, cwd = root) {
  const child = spawn(command, args, { cwd, env, stdio: "inherit" });
  child.on("error", (e) => console.error(e.message));
  owned.push(child);
  return child;
}
async function ready(url, child, token) {
  const deadline = Date.now() + 60000;
  while (Date.now() < deadline) {
    if (abort.signal.aborted || child?.exitCode != null || child?.signalCode)
      throw Error("Test service stopped before readiness");
    try {
      const r = await fetch(url, { signal: AbortSignal.timeout(1500) });
      if (r.ok) {
        if (token) {
          const identity = await r.json().catch(() => ({}));
          if (identity.token !== token || identity.disposable !== true) {
            const error = new Error(
              "Refuse to use a backend with a mismatched disposable identity",
            );
            error.code = "IDENTITY";
            throw error;
          }
        }
        return;
      }
    } catch (error) {
      if (error.code === "IDENTITY") throw error;
    }
    await new Promise((ok) => setTimeout(ok, 200));
  }
  throw Error("Disposable service readiness timed out");
}
async function stop(child) {
  if (!child.pid || child.exitCode != null || child.signalCode) return;
  await new Promise((ok) => {
    const timer = setTimeout(() => child.kill("SIGKILL"), 5000);
    child.once("exit", () => {
      clearTimeout(timer);
      ok();
    });
    child.kill("SIGTERM");
  });
}
let directory;
try {
  directory = await mkdtemp(join(tmpdir(), "retinascope-e2e-"));
  const token = randomUUID();
  await writeFile(join(directory, ".owner"), token, { mode: 0o600 });
  const apiURL =
    process.env.RETINASCOPE_E2E_API || `http://127.0.0.1:${await port()}`;
  const webURL = `http://127.0.0.1:${await port()}`;
  const external = !!process.env.RETINASCOPE_E2E_API;
  const target = new URL(apiURL);
  if (
    !["127.0.0.1", "localhost"].includes(target.hostname) ||
    target.username ||
    target.password ||
    target.pathname !== "/"
  )
    throw Error("E2E API must be a loopback test instance");
  if (external && !process.env.RETINASCOPE_E2E_TOKEN)
    throw Error("External E2E API requires its disposable instance token");
  const inherited = Object.fromEntries(
    Object.entries(process.env).filter(
      ([name]) =>
        !/^(RETINASCOPE_|DEEPSEEK_|EMBEDDING_|LANGSMITH_|LANGCHAIN_)/i.test(
          name,
        ) &&
        ![
          "ALLOWED_ORIGINS",
          "MAX_TURNS",
          "MAX_UPLOAD_BYTES",
          "MAX_IMAGE_PIXELS",
          "CONSULT_TIMEOUT_SECONDS",
        ].includes(name.toUpperCase()),
    ),
  );
  const env = {
    ...inherited,
    RETINASCOPE_E2E_API: apiURL,
    RETINASCOPE_E2E_WEB: webURL,
    RETINASCOPE_E2E_RUN_DIR: directory,
    RETINASCOPE_E2E_TOKEN: external ? process.env.RETINASCOPE_E2E_TOKEN : token,
    RETINASCOPE_E2E_REAL_MODEL: process.env.RETINASCOPE_E2E_REAL_MODEL || "0",
    DEEPSEEK_API_KEY: "",
    RETINASCOPE_API_KEY: "",
    LANGSMITH_TRACING: "false",
    LANGCHAIN_TRACING_V2: "false",
    ANONYMIZED_TELEMETRY: "False",
    HF_HUB_OFFLINE: "1",
    TRANSFORMERS_OFFLINE: "1",
    OMP_NUM_THREADS: "2",
  };
  let backend;
  if (!external) {
    const python =
      process.env.RETINASCOPE_E2E_PYTHON ||
      join(
        root,
        ".venv",
        process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
      );
    if (!existsSync(python))
      throw Error("Run uv sync --extra dev before browser tests");
    backend = start(
      python,
      [
        "-m",
        "uvicorn",
        "tests.e2e_server:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        target.port,
        "--no-access-log",
      ],
      env,
    );
  }
  await ready(apiURL + "/api/v1/__e2e__", backend, env.RETINASCOPE_E2E_TOKEN);
  const frontend = start(
    process.execPath,
    [
      join(web, "node_modules/vite/bin/vite.js"),
      "--host",
      "127.0.0.1",
      "--port",
      new URL(webURL).port,
      "--strictPort",
    ],
    { ...env, RETINASCOPE_DEV_API_TARGET: apiURL },
    web,
  );
  await ready(webURL, frontend);
  const test = start(
    process.execPath,
    [
      join(web, "node_modules/@playwright/test/cli.js"),
      "test",
      ...process.argv.slice(2),
    ],
    env,
    web,
  );
  abort.signal.addEventListener("abort", () => test.kill("SIGTERM"), {
    once: true,
  });
  const code = await new Promise((ok) =>
    test.once("exit", (code) => ok(code ?? 1)),
  );
  process.exitCode = code;
} catch (e) {
  console.error(e.message);
  process.exitCode = 1;
} finally {
  await Promise.all(owned.reverse().map(stop));
  if (directory) await rm(directory, { recursive: true, force: true });
}
