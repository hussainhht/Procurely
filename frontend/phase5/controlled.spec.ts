import { test, expect } from "@playwright/test";
import fs from "node:fs";
import { setTimeout as pause } from "node:timers/promises";

const dir = "../.local/";
const output = dir + "phase5-turns.jsonl";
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
  C1: "How many purchase orders were created in calendar year 2014?",
  C2: "What about 2013?",
  C3: "What was the total IT spending in 2014?",
  C4: "Calendar year.",
  H1: "Count zero-dollar line items created in calendar year 2013.",
  H2: "What net amount was recorded on purchase order 4500236642 for Correctional Health Care Services?",
});
const priority = ["Q02", "Q03", "Q04"];
const primary = [
  ...priority,
  "C1",
  "C2",
  "C3",
  "C4",
  "H1",
  "H2",
  ...Object.keys(cases).filter(
    (k) => k.startsWith("Q") && !priority.includes(k),
  ),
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
  if (fs.existsSync(ledger) || fs.existsSync(output))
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
      const follow = ["C2", "C4"].includes(id);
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
          start,
          total_ms: last - start,
          http: res.status(),
        }) + "\n",
      );
      console.log(model, id, status);
      expect(submitted).toBe(before + 1);
      if (!res.ok()) {
        if (status === "invalid_query") continue;
        break;
      }
      expect(body.mock).toBe(false);
      expect(body.model).toBe(model);
      await expect(page.locator(".answer").last()).toBeVisible();
      if (priority.includes(id)) {
        await page.screenshot({
          path: dir + "phase5-" + model + "-" + id + ".png",
        });
        await button("View evidence").click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await page.keyboard.press("Escape");
      }
    }
    const rows = fs
      .readFileSync(output, "utf8")
      .trim()
      .split("\n")
      .map((x) => JSON.parse(x));
    if (rows.some((r) => r.http !== 200 && r.status !== "invalid_query"))
      return;
  }
});
