import { test, expect } from "@playwright/test";
import fs from "node:fs";
import { setTimeout as pause } from "node:timers/promises";

const dir = "../.local/";
const output = dir + "phase51-turns.jsonl";
const ledger = dir + "live_budget_phase5.json";
const cases: Record<string, string> = Object.fromEntries(
  [
    ...fs
      .readFileSync("../docs/data-analysis/08-benchmark-queries.md", "utf8")
      .matchAll(/Question:\*\* \*"(.*?)"\*/g),
  ].map((m, i) => ["Q" + String(i + 1).padStart(2, "0"), m[1]]),
);
if (Object.keys(cases).length !== 20) throw Error("Incomplete benchmark set");
Object.assign(cases, {
  change: "What about 2015?",
  calendar: "How many purchase orders were created in 2013?",
  fiscal: "How many purchase orders were created in 2013?",
  cy: "Calendar year.",
  fy: "Fiscal year.",
});
const priority = ["Q02"];
const primary = [
  "Q03",
  "Q04",
  "Q02",
  "change",
  "calendar",
  "cy",
  "fiscal",
  "fy",
  "Q08",
  "Q07",
];
test("explicit bounded application walkthrough", async ({ page, request }) => {
  const registry = await (await request.get("/api/models")).json();
  expect(registry).toMatchObject({
    mock: false,
    live: true,
    default: "gemini-3.5-flash-lite",
  });
  expect(await (await request.get("/api/health")).json()).toMatchObject({
    status: "ready",
    live: true,
    mock: false,
  });
  if (
    process.env.PROCURELY_SESSION !== "phase51" ||
    JSON.parse(fs.readFileSync(ledger, "utf8")).calls.length !== 17 ||
    fs.existsSync(output)
  )
    throw Error("Existing evaluation. Do not restart.");
  fs.writeFileSync(output, "", { flag: "wx" });
  let last = 0,
    submitted = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/api/chat")) submitted++;
  });
  await page.goto("/");
  await page.reload();
  const modelPicker = page.getByLabel("Model", { exact: true });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(modelPicker).toBeEnabled();
  for (const model of [
    "gemini-3.5-flash-lite",
    "gemini-helium",
    "gemini-4-hydrogen",
  ]) {
    if (
      !registry.models.some(
        (m: { id: string; available: boolean }) =>
          m.id === model && m.available,
      )
    )
      break;
    await modelPicker.selectOption(model);
    for (const id of model === registry.default ? primary : priority) {
      const follow = ["change", "cy", "fy"].includes(id);
      if (!follow) {
        const created = page.waitForResponse("**/api/conversations");
        await button("New chat").click();
        expect((await created).ok()).toBe(true);
        await expect(page.locator(".answer")).toHaveCount(0);
      }
      const input = page.getByRole("textbox", { name: "Question" });
      await input.fill(cases[id]);
      const before = submitted;
      await pause(Math.max(0, last + 13200 - Date.now()));
      const response = page.waitForResponse("**/api/chat", { timeout: 125000 });
      const start = Date.now();
      await button("Send question").click();
      const res = await response;
      last = Date.now();
      const body = await res.json();
      const { status, answer, query, data, notes, metadata } = body;
      fs.appendFileSync(
        output,
        JSON.stringify({
          id,
          model,
          question: cases[id],
          status,
          answer,
          query,
          data,
          notes,
          metadata,
          diagnostic: body.diagnostic,
          start,
          total_ms: last - start,
          http: res.status(),
        }) + "\n",
      );
      console.log(model, id, status);
      expect(submitted).toBe(before + 1);
      if (!res.ok()) {
        await page.screenshot({ path: dir + "phase51/live-failure.png" });
        return;
      }
      expect(body.mock).toBe(false);
      expect(body.model).toBe(model);
      await expect(page.locator(".answer").last()).toBeVisible();
      await expect(page.locator(".answer").last()).toHaveText(answer);
      await page.screenshot({
        path: dir + "phase51/live-" + model + "-" + id + ".png",
      });
      if (
        id === "Q02" &&
        (data[0]?.orders !== 10222 || query?.metric !== "orders")
      )
        return;
      if (priority.includes(id)) {
        await button("View evidence").click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await page.keyboard.press("Escape");
      }
    }
  }
});
