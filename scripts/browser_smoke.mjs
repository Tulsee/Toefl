import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, rm } from "node:fs/promises";
import { createServer } from "node:net";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const browser = process.env.BANDWISE_TEST_BROWSER
  ?? join(process.env["ProgramFiles(x86)"] ?? "C:/Program Files (x86)", "Microsoft/Edge/Application/msedge.exe");
const python = process.env.BANDWISE_TEST_PYTHON ?? join(root, "services/local_api/.venv/Scripts/python.exe");
if (!existsSync(browser) || !existsSync(python)) throw new Error("Set BANDWISE_TEST_BROWSER and BANDWISE_TEST_PYTHON.");
if (!existsSync(join(root, "apps/web/dist/index.html"))) throw new Error("Build the web frontend first.");
await mkdir(join(root, "data"), { recursive: true });
const scratch = await mkdtemp(join(root, "data", "browser-smoke-"));
const processes = [];
let connection;

function run(path, args, env = process.env) {
  const child = spawn(path, args, { cwd: root, env, windowsHide: true, stdio: "ignore" });
  child.on("error", (error) => { child.launchError = error; });
  processes.push(child);
  return child;
}

async function freePort() {
  const server = createServer();
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

async function waitFor(description, check) {
  const end = Date.now() + 25_000;
  while (Date.now() < end) {
    for (const child of processes) {
      if (child.launchError) throw child.launchError;
      if (child.exitCode !== null) throw new Error(`A process exited before ${description} (${child.exitCode}).`);
    }
    const value = await check();
    if (value) return value;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`Timed out waiting for ${description}.`);
}

const http = async (url, options) => {
  try { return await fetch(url, { ...options, signal: AbortSignal.timeout(1000) }); }
  catch { return null; }
};

try {
  const [port, debugPort] = await Promise.all([freePort(), freePort()]);
  const url = `http://127.0.0.1:${port}`;
  run(python, ["-m", "uvicorn", "app.main:app", "--app-dir", "services/local_api", "--port", String(port)],
    { ...process.env, BANDWISE_DATA_DIR: join(scratch, "learner") });
  await waitFor("the local app", async () => (await http(`${url}/api/health`))?.ok);
  const setup = await http(`${url}/api/settings`, {
    method: "PUT", headers: { "X-Bandwise": "1", "Content-Type": "application/json" },
    body: JSON.stringify({ name: "Browser Test", onboarded: true }),
  });
  assert.ok(setup?.ok);

  run(browser, ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
    "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
    `--user-data-dir=${join(scratch, "browser")}`, `--remote-debugging-port=${debugPort}`, url]);
  const target = await waitFor("the browser tab", async () => {
    const result = await http(`http://127.0.0.1:${debugPort}/json/list`);
    return result?.ok && (await result.json()).find(
      (entry) => entry.type === "page" && entry.url.startsWith(`${url}/`),
    );
  });
  connection = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    connection.addEventListener("open", resolve, { once: true });
    connection.addEventListener("error", reject, { once: true });
  });
  let id = 0;
  const pending = new Map();
  connection.addEventListener("message", ({ data }) => {
    const message = JSON.parse(data);
    pending.get(message.id)?.(message);
    pending.delete(message.id);
  });
  async function cdp(method, params) {
    const requestId = ++id;
    const reply = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(requestId);
        reject(new Error(`${method} timed out`));
      }, 10_000);
      pending.set(requestId, (message) => { clearTimeout(timer); resolve(message); });
      connection.send(JSON.stringify({ id: requestId, method, params }));
    });
    if (reply.error) throw new Error(reply.error.message);
    return reply.result;
  }
  async function evaluate(expression) {
    const value = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (value.exceptionDetails) throw new Error(value.exceptionDetails.exception?.description ?? "Page evaluation failed.");
    return value.result.value;
  }
  const has = (text) => evaluate(`document.body?.innerText.includes(${JSON.stringify(text)}) ?? false`);
  const goto = (route) => cdp("Page.navigate", { url: url + route });
  const click = (text) => evaluate(`[...document.querySelectorAll("button")].findLast(
    (button) => button.textContent.trim().includes(${JSON.stringify(text)})
  )?.click()`);
  const questionTimes = () => evaluate(`Array.from(document.querySelectorAll('[aria-label^="Question time elapsed"]'),
    (timer) => timer.textContent.trim().split(":").reduce((time, part) => time * 60 + Number(part), 0))`);

  await waitFor("the home page", () => has("Browser Test"));
  console.log("Loaded local app");
  const { userAgent } = await cdp("Browser.getVersion");
  const { identifier: installGuard } = await cdp("Page.addScriptToEvaluateOnNewDocument", {
    source: "window.addEventListener('beforeinstallprompt', (event) => { if (event.isTrusted) event.stopImmediatePropagation(); });",
  });
  const androidAgent = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36";
  await cdp("Emulation.setUserAgentOverride", { userAgent: androidAgent });
  await goto("/");
  await waitFor("the Android install button", () => has("Install Bandwise"));
  await click("Install Bandwise");
  await waitFor("the Android shortcut instructions", () => has("Install and create shortcut"));
  assert.equal(await has("Create shortcut"), true);
  await cdp("Emulation.setUserAgentOverride", { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 Mobile Safari/604.1" });
  await goto("/");
  await waitFor("the iPhone install button", () => has("Install Bandwise"));
  await click("Install Bandwise");
  await waitFor("the iPhone shortcut instructions", () => has("Open as Web App"));
  await cdp("Emulation.setUserAgentOverride", { userAgent: androidAgent });
  await goto("/");
  await waitFor("the install button before the native prompt", () => has("Install Bandwise"));
  assert.equal(await evaluate(`window.dispatchEvent(Object.assign(new Event("beforeinstallprompt", { cancelable: true }), {
    prompt: async () => ({ outcome: "accepted" }),
  }))`), false);
  await click("Install Bandwise");
  await waitFor("the install button to hide after acceptance", async () => !(await has("Install Bandwise")));
  await cdp("Page.removeScriptToEvaluateOnNewDocument", { identifier: installGuard });
  await cdp("Emulation.setUserAgentOverride", { userAgent });
  await goto("/learn/resources");
  await waitFor("the offline source catalog", () => has("Resource catalog"));
  await cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  await evaluate(`document.querySelector('aside nav a[href="/vocabulary-grammar"]').click()`);
  await waitFor("vocabulary and grammar page from the sidebar", async () => (await evaluate(
    `document.querySelector('aside nav a[href="/vocabulary-grammar"]').getAttribute("aria-current") === "page"`,
  )) && (await has("Mark as known")) && (await has("brief and clear"))
    && (await has("1304 words")) && (await has("aquifer")));
  await click("Mark as known");
  const oneKnown = () => evaluate(String.raw`/\b1 of \d+ words marked as known/.test(document.body.innerText)`);
  await waitFor("a word marked as known", oneKnown);
  await cdp("Page.reload");
  await waitFor("the known word after reload", async () => (await oneKnown()) && (await has("Mark as known")));
  await click("Flashcards");
  await waitFor("the first flashcard", () => has("Card 1 of"));
  await evaluate(`document.querySelector('[aria-label^="Show the meaning"]').click()`);
  await waitFor("the flashcard meaning", () => evaluate(`Boolean(document.querySelector('[aria-label^="Hide the meaning"]'))`));
  await click("I know this");
  await waitFor("the next flashcard", () => has("Card 2 of"));
  console.log("Word list, known words and flashcards work");
  await evaluate(`document.querySelector('nav[aria-label="Vocabulary and grammar"] a[href="/vocabulary-grammar/grammar"]').click()`);
  await waitFor("the expanded grammar rule book", async () => (await has("Subject–verb agreement"))
    && (await has("71 of 71 topics")));
  await evaluate(`document.querySelector('a[href="/vocabulary-grammar/grammar/present-perfect-continuous"]').click()`);
  await waitFor("a new grammar topic with examples", () => has("I have been working on this essay since Monday."));
  await goto("/vocabulary-grammar/grammar");
  await waitFor("the grammar topic list", () => has("Subject–verb agreement"));
  await evaluate(`document.querySelector('a[href="/vocabulary-grammar/grammar/indirect-questions"]').click()`);
  await waitFor("a grammar topic with its common mistakes", async () => (await has("Where learners get confused"))
    && (await has("Do you know where the library is?")));
  await click("Start practice");
  await waitFor("a sentence drill for the grammar topic", () => evaluate(`Boolean(document.querySelector('[aria-label="Your sentence"]'))`));
  console.log("Grammar rules open and start a matching drill");
  await goto("/vocabulary-grammar/practice");
  await waitFor("vocabulary drill shortcut", () => has("Start word completion"));
  await click("Start vocabulary");
  await waitFor("vocabulary question timers", async () => (await questionTimes()).length > 1);
  await waitFor("the first question timer to run", async () => (await questionTimes())[0] >= 1);
  await evaluate(`document.querySelectorAll("fieldset")[1].querySelector("input").focus()`);
  await waitFor("the second question timer to run", async () => (await questionTimes())[1] >= 1);
  const timesBeforeReload = await questionTimes();
  const originalTimeOrigin = await evaluate("performance.timeOrigin");
  await cdp("Page.reload");
  await waitFor("saved question timers after reload", async () => {
    if (await evaluate("performance.timeOrigin") === originalTimeOrigin) return false;
    const times = await questionTimes();
    return times[0] === timesBeforeReload[0] && times[1] >= timesBeforeReload[1];
  });
  await goto("/vocabulary-grammar/practice");
  await waitFor("grammar shortcut", () => has("Start grammar"));
  await click("Start grammar");
  await waitFor("grammar question timer", async () => {
    const sentenceBuilder = await evaluate(`Boolean(document.querySelector('[aria-label="Your sentence"]'))`);
    return sentenceBuilder && (await questionTimes())[0] >= 1;
  });
  await goto("/vocabulary-grammar/practice");
  await waitFor("the word completion shortcut", () => has("Start word completion"));
  await click("Test");
  await click("Start word completion");
  await waitFor("the timed word completion intro", () => has("Start Complete the Words"));
  await click("Start Complete the Words");
  await waitFor("individual word timers and a timed drill countdown", async () => (await questionTimes()).length > 1 && (await evaluate(
    `Boolean(document.querySelector('[aria-label^="Part time remaining"]'))`,
  )));
  await goto("/practice");
  await waitFor("generated practice controls", () => has("Generate practice"));
  await click("Generate practice");
  await waitFor("a generated sentence drill", () => has("Generated practice draft"));
  await click("Check answers");
  await waitFor("answer confirmation", () => has("Check your answers now?"));
  await click("Check answers");
  await waitFor("guided drill feedback", () => has("Read each explanation, then continue."));
  console.log("Completed generated drill");
  await goto("/tests");
  await waitFor("official score history", () => has("Official score history"));
  console.log("Loaded official score history");

  const bytes = await evaluate(`(async () => {
    const stream = await Promise.race([
      navigator.mediaDevices.getUserMedia({ audio: true }),
      new Promise((_, reject) => setTimeout(() => reject(new Error("Microphone permission was not granted.")), 5000)),
    ]);
    try {
      const recorder = new MediaRecorder(stream);
      return await new Promise((resolve) => {
        recorder.ondataavailable = (event) => resolve(event.data.size);
        recorder.start();
        setTimeout(() => recorder.stop(), 450);
      });
    } finally { stream.getTracks().forEach((track) => track.stop()); }
  })()`);
  assert.ok(bytes > 0, "Chromium should capture nonempty simulated microphone audio.");
  console.log("Browser smoke passed: sidebar and Vocabulary & Grammar page, word list and flashcards, grammar rules, drills in both modes, question timers and reload, catalog, generated drill and feedback, official scores, simulated microphone.");
} finally {
  connection?.close();
  for (const child of processes.reverse()) child.kill();
  await Promise.all(processes.map((child) => child.exitCode === null && !child.launchError
    ? new Promise((resolve) => {
        child.once("close", resolve);
        setTimeout(resolve, 2000).unref();
      }) : undefined));
  await rm(scratch, { recursive: true, force: true, maxRetries: 6, retryDelay: 200 });
}
