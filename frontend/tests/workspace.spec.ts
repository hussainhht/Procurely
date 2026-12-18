import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { format } from "../src/Results";
const input = (page: Page) => page.getByRole("textbox", { name: "Question" });
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
async function shot(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({ path: "../.local/phase6/" + name + ".png" });
}
async function audit(page: Page) {
  const report = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(
    report.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
  ).toEqual([]);
}
test.beforeEach(async ({ request }) => {
  expect(await (await request.get("/api/models")).json()).toMatchObject({
    mock: true,
    live: false,
  });
});
test("exact amounts", () => {
  expect(format("net", "-9007199254740993.09")).toBe(
    "-$9,007,199,254,740,993.09",
  );
  expect(format("net", null)).toBe("Unavailable");
  expect(format("median", "0.005")).toBe("$0.005");
});
for (const mobile of [false, true])
  for (const theme of ["light", "dark"] as const) {
    const name = (mobile ? "mobile" : "desktop") + "-" + theme;
    test(name, async ({ page }) => {
      if (mobile) await page.setViewportSize({ width: 390, height: 844 });
      await page.emulateMedia({ colorScheme: theme });
      await page.goto("/");
      await expect(
        page.getByText("Scripted demo", { exact: true }),
      ).toBeVisible();
      await shot(page, name);
      await page.getByText("Which fiscal quarter", { exact: false }).click();
      await input(page).press("Enter");
      await expect(page.locator(".bar").first()).toContainText(
        "$28,804,820,727.65",
      );
      await shot(page, name + "-result");
      await button(page, "View table").click();
      await expect(page.locator("td").first()).toContainText("2014-2015 Q4");
      await button(page, "View evidence").click();
      await expect(page.getByRole("dialog")).toContainText("Database results");
      await shot(page, name + "-evidence");
      await audit(page);
      await page.keyboard.press("Escape");
      await expect(button(page, "View evidence")).toBeFocused();
      await button(page, "View chart").click();
      await audit(page);
    });
  }
test("saved evaluation, theme tokens and passive model selection", async ({
  page,
}) => {
  let submissions = 0;
  await page.route("**/api/chat", (r) => {
    submissions++;
    return r.abort();
  });
  await page.goto("/");
  await page.reload();
  await page.getByLabel("Model", { exact: true }).selectOption("gemini-helium");
  for (const scheme of ["light", "dark"]) {
    await button(page, scheme + " theme").click();
    await expect(page.locator("body")).toHaveCSS(
      "background-color",
      scheme === "light" ? "rgb(255, 255, 255)" : "rgb(22, 31, 44)",
    );
    if (scheme === "dark")
      await page.setViewportSize({ width: 390, height: 844 });
    if (scheme === "dark") await button(page, "Toggle navigation").click();
    await button(page, "Evaluation").click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText("Provider unavailable");
    await expect(dialog).toContainText("1,256");
    await expect(dialog).toContainText("benchmarks not attempted");
    await expect(dialog).toContainText("20 of 20");
    await shot(page, "evaluation-" + scheme);
    await audit(page);
    await dialog.locator("summary").first().click();
    await expect(dialog).toContainText("28,804,820,727.65");
    expect(await dialog.evaluate((d) => d.scrollWidth <= d.clientWidth)).toBe(
      true,
    );
    await page.keyboard.press("Escape");
  }
  expect(submissions).toBe(0);
});
test("navigation, theme and keyboard", async ({ page }) => {
  await page.goto("/");
  await audit(page);
  for (const title of [
    "Dataset",
    "Evaluation",
    "Settings",
    "Help & shortcuts",
  ]) {
    await button(page, title).click();
    await expect(page.getByRole("dialog", { name: title })).toBeVisible();
    if (title === "Settings" || title === "Dataset")
      await shot(page, title.toLowerCase());
    await page.keyboard.press("Escape");
  }
  await button(page, "system theme").click();
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(22, 31, 44)",
  );
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await button(page, "dark theme").click();
  await page.reload();
  await expect(button(page, "dark theme")).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await audit(page);
  await page.keyboard.press("Control+k");
  await expect(input(page)).toBeFocused();
  await input(page).press("Shift+Enter");
  await expect(input(page)).toHaveValue("\n");
  await page.setViewportSize({ width: 768, height: 900 });
  await shot(page, "tablet");
  await button(page, "Toggle navigation").click();
  await button(page, "Dataset").click();
  await expect(page.getByRole("dialog")).toContainText("346,018");
});
test("real sessions, model choice, follow-up and clear", async ({ page }) => {
  await page.goto("/");
  const asks: Record<string, string>[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/chat")) asks.push(r.postDataJSON());
  });
  const send = async (q: string, text: string) => {
    await input(page).fill(q);
    await input(page).press("Enter");
    await expect(page.locator(".answer").last()).toContainText(text);
  };
  await send("How many orders in calendar year 2014?", "70,510");
  await page.getByLabel("Model", { exact: true }).selectOption("gemini-helium");
  await send("What about 2013?", "66,541");
  expect(asks[1].model).toBe("gemini-helium");
  await button(page, "New chat").click();
  await send("IT spending in 2014?", "calendar year");
  expect(asks[2].conversation_id).not.toBe(asks[1].conversation_id);
  await send("Calendar year.", "$1,772,860,634.02");
  await send("shipping", "unavailable");
  await button(page, "Clear chat").click();
  await page
    .getByRole("dialog")
    .getByText("Clear chat", { exact: true })
    .last()
    .click();
  await expect(page.locator(".history button")).toHaveCount(1);
  await page.locator(".history button").click();
  await expect(page.locator(".answer")).toHaveCount(2);
  await send("Show spending by fiscal year.", "2012-2013");
  await expect(page.locator(".recharts-line-curve")).toBeVisible();
  await shot(page, "trend");
});
test("pending, duplicate prevention, recoverable errors and offline", async ({
  page,
}) => {
  let count = 0,
    release!: () => void;
  const wait = new Promise<void>((r) => (release = r));
  let status = "rate_limit";
  await page.route("**/api/chat", async (route) => {
    count++;
    await wait;
    await route.fulfill({
      status: status === "rate_limit" ? 429 : 503,
      json: { status, message: "private detail" },
    });
  });
  await page.goto("/");
  await input(page).fill("Orders?");
  await input(page).press("Enter");
  await input(page).press("Enter");
  await expect(button(page, "Send question")).toBeDisabled();
  await shot(page, "loading");
  release();
  await expect(page.getByRole("alert")).toContainText("limit reached");
  expect(count).toBe(1);
  await shot(page, "error");
  for (const [code, txt] of Object.entries({
    db_timeout: "timed out",
    db_unavailable: "Database unavailable",
    invalid_request: "Check your question",
    llm_unavailable: "did not respond",
    live_disabled: "inference is disabled",
  })) {
    status = code;
    await button(page, "Retry").click();
    await expect(page.getByRole("alert")).toContainText(txt);
    await expect(page.getByRole("alert")).not.toContainText("private detail");
  }
  await page.route("**/api/chat", (r) => r.abort());
  await button(page, "Retry").click();
  await expect(page.getByRole("alert")).toContainText("Cannot reach");
  await button(page, "Edit question").last().click();
  await expect(input(page)).toHaveValue("Orders?");
  expect(count).toBe(6);
});
test("disabled inference and unavailable registry entry", async ({ page }) => {
  await page.route("**/api/models", (r) =>
    r.fulfill({
      json: {
        mock: false,
        live: false,
        default: "a",
        models: [
          { id: "a", available: true },
          { id: "b", available: false },
        ],
      },
    }),
  );
  await page.route("**/api/health", (r) =>
    r.fulfill({ json: { mock: false, live: false, status: "ready" } }),
  );
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("inference is disabled");
  await expect(page.locator("option[value=b]")).toBeDisabled();
  await input(page).fill("Orders?");
  await expect(button(page, "Send question")).toBeDisabled();
});
test("narrow screen, remaining starters and new context", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/");
  for (const i of [0, 2, 3]) {
    await page.locator(".suggest button").nth(i).click();
    await button(page, "Send question").click();
    await expect(page.locator(".answer")).toBeVisible();
    if (i === 0) await expect(page.locator(".answer")).toContainText("10,222");
    if (i === 2) await expect(page.locator(".answer")).toContainText("3,839");
    await shot(page, "narrow-" + i);
    await button(page, "New chat").click();
  }
});
test("empty and token evidence", async ({ page }) => {
  await page.route("**/api/chat", (r) =>
    r.fulfill({
      json: {
        ...r.request().postDataJSON(),
        conversation_id: "a",
        mock: true,
        status: "empty",
        query: {
          metric: "orders",
          by: "all",
          sort: "highest",
          filters: [],
          limit: 10,
        },
        answer: "No matching records were found.",
        data: [],
        notes: [],
        metadata: {
          db_ms: 1,
          elapsed_ms: 2,
          usage: [{ input: 12, total: 15 }],
        },
      },
    }),
  );
  await page.goto("/");
  await input(page).fill("Nothing");
  await input(page).press("Enter");
  await expect(page.locator(".answer")).toContainText("No matching");
  await button(page, "View evidence").click();
  await expect(page.getByRole("dialog")).toContainText("total 15");
});

test("scoped answers, one note, failed follow-up and manual recovery", async ({
  page,
}) => {
  await page.goto("/");
  async function ask(q: string) {
    await input(page).fill(q);
    await input(page).press("Enter");
  }
  await ask("How many purchase orders were created in June 2014?");
  await expect(page.locator(".answer")).toContainText(
    "10,222 distinct purchase orders in June 2014",
  );
  await ask("What about 2015?");
  await expect(page.locator(".answer").last()).toContainText(
    "9,064 distinct purchase orders in June 2015",
  );
  await expect(page.locator(".quality")).toHaveCount(1);
  await shot(page, "conversation");
  await button(page, "Clear chat").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Clear chat" })
    .click();
  await ask("How many purchase orders were created in June 2014?");
  await page.locator(".quality summary").click();
  await shot(page, "single");
  await page.route(
    "**/api/chat",
    (r) => r.fulfill({ status: 422, json: { status: "invalid_query" } }),
    { times: 1 },
  );
  await ask("What about 2015?");
  await expect(page.getByRole("alert")).toContainText("valid analysis");
  await expect(page.locator(".question").last()).toHaveText("What about 2015?");
  await audit(page);
  await shot(page, "failed");
  await page
    .getByLabel("Model", { exact: true })
    .selectOption("gemini-4-hydrogen");
  await button(page, "Retry").click();
  await expect(page.locator(".answer").last()).toContainText(
    "9,064 distinct purchase orders in June 2015",
  );
  await expect(page.locator(".quality")).toHaveCount(1);
  await shot(page, "followup");
  await button(page, "New chat").click();
  await ask("How many purchase orders were created in 2013?");
  await expect(button(page, "Fiscal year")).toBeVisible();
  await shot(page, "clarification");
  await button(page, "Fiscal year").click();
  await input(page).press("Enter");
  await expect(page.locator(".answer").last()).toContainText("68,749");
  await button(page, "New chat").click();
  await button(page, "dark theme").click();
  await page.locator(".suggest button").last().click();
  await input(page).press("Enter");
  await expect(page.locator(".bar")).toHaveCount(5);
  await expect(page.locator(".answer")).not.toContainText("Social Services");
  await shot(page, "ranking");
  await audit(page);
  await button(page, "View table").click();
  await shot(page, "table");
});
