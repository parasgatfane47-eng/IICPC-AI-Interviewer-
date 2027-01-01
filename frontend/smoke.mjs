const origin = process.env.TEST_ORIGIN || "http://127.0.0.1:8091";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome", headless: true });
const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
const errors = [],
  sessions = [];
p.on("console", (m) => {
  if (m.type() === "error") console.log(m.text());
});
p.on("requestfailed", (r) => console.log(r.url(), r.failure()));
p.on("pageerror", (e) => {
  errors.push(e);
  console.log(e);
});
p.on("response", async (r) => {
  if (r.url().endsWith("/start") && r.ok())
    sessions.push((await r.json()).session_id);
});
const button = (name) => p.getByRole("button", { name, exact: true });
const click = (name) => button(name).click();
async function ready() {
  await p
    .locator("[role=status]")
    .waitFor({ state: "hidden", timeout: 180000 });
  if (await p.locator("[role=alert]").count())
    throw Error(await p.locator("[role=alert]").innerText());
}
try {
  await p.goto(origin, {
    waitUntil: "domcontentloaded",
    timeout: 90000,
  });
  await p.locator("h1").first().waitFor({ timeout: 15000 });
  await p.evaluate(() => document.fonts.ready);
  for (const width of [1440, 1280, 390]) {
    await p.setViewportSize({ width, height: width === 390 ? 844 : 960 });
    await p.screenshot({ path: "preview" + width + ".png", fullPage: true });
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    );
  }
  if (!process.argv.includes("--preview")) {
    await p.setViewportSize({ width: 1320, height: 890 });
    await click("Use sample profile");
    await click("Start interview");
    await ready();
    await click("Pause");
    await click("Resume");
    await ready();
    await p.locator("textarea").fill("Please use June to September 2025.");
    await click("Submit answer");
    await ready();
    await click("End");
    await click("End interview");
    await ready();
    const download = p.waitForEvent("download");
    await click("JSON");
    assert((await download).suggestedFilename().endsWith(".json"));
    console.log("AI-only session, pause, resume and JSON passed");
    await click("New interview");
    await p.getByRole("button", { name: /Copilot You/ }).click();
    await click("Start interview");
    await ready();
    await click("New topic");
    await p
      .locator("input.edit")
      .fill("What is the difference between Python lists and tuples?");
    await p
      .locator("textarea")
      .fill("Python lists are immutable, whereas tuples are mutable.");
    await click("Record answer");
    await ready();
    await p
      .getByText("clear · disputed", { exact: false })
      .or(p.getByText("partial · disputed", { exact: false }))
      .first()
      .waitFor({ timeout: 5000 });
    await click("End");
    await click("End interview");
    await ready();
    await click("Rankings");
    for (const checkbox of await p.getByRole("checkbox").all())
      await checkbox.check();
    await click("Compare candidates (2)");
    await ready();
    await p.getByText("Sample ranking").waitFor({ timeout: 5000 });
    console.log("Copilot, disputed claim and ranking passed");
  }
  if (!process.argv.includes("--preview")) {
    await click("New interview");
    if (await button("Use my own profile").count())
      await click("Use my own profile");
    const doc = await browser.newPage();
    for (const [i, text] of [
      "Technical Skills\nPython, SQL\nProjects\nStudyLens\n- Implemented ranked retrieval of study notes with Python.",
      "Top Skills\nPython\nSQL\nProjects\nStudyLens\nCompared search results for different chunk sizes.",
    ].entries()) {
      await doc.setContent("<pre>" + text + "</pre>");
      await p.locator("input[type=file]").nth(i).setInputFiles({
        name: i ? "profile.pdf" : "cv.pdf",
        mimeType: "application/pdf",
        buffer: await doc.pdf(),
      });
    }
    await doc.close();
    await p.locator("textarea").fill("## Requirements\n- Python\n- SQL");
    await click("Start interview");
    await ready();
    await button("End").waitFor();
    await click("End");
    await click("End interview");
    await ready();
    console.log("CV and LinkedIn PDF session passed");
  }
  assert.equal(errors.length, 0);
} catch (e) {
  console.log((await p.locator("body").innerText()).slice(0, 1200));
  throw e;
} finally {
  for (const id of sessions)
    await p.request.delete(origin+"/interview/" + id);
  await browser.close();
}
