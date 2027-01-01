const origin = process.env.TEST_ORIGIN || "http://127.0.0.1:8091";
import {chromium} from "playwright-core";
import assert from "node:assert/strict";

const browser = await chromium.launch({channel:"chrome",headless:true});
const page = await browser.newPage({viewport:{width:1400,height:980}});
const api = origin+"/competition";
const ids = [];
const errors = [];
page.setDefaultTimeout(14000);
page.on("pageerror", e=>errors.push(e.message));
page.on("response", async r=>{
  if (r.url() === api+"/start" && r.ok()) ids.push((await r.json()).id);
  if (!r.ok()) console.log(r.url(),r.status());
});
async function click(name) {
  await page.getByRole("button",{name,exact:typeof name==="string"}).first().click();
  await page.locator("[role=status]").waitFor({state:"hidden"});
  if(await page.locator("[role=alert]").count()) throw Error(await page.locator("[role=alert]").innerText());
}
async function answer(text){
  await page.getByLabel("Candidate answer").fill(text);
  await click("Submit answer");
}
try{
  await page.goto(origin+"#competition");
  await click(/Candidate 04/);
  await click(/^Copilot/);
  await click("Start interview");
  await page.getByLabel("Suggested question").fill("In Jotter API, what expression does get directly return?");
  await click("Ask question");
  await answer("get directly returns True.");
  await page.locator(".contradicted details").waitFor();
  assert.match(await page.locator(".snippet").first().innerText(),/return self.notes.get/);
  await click("Pause & return");
  await click("Resume");
  await click("Ask question");
  await answer("Correction, get directly returns self.notes.get(note_id).");
  await page.locator(".resolved details").waitFor();
  assert.equal(await page.locator(".contradicted details").count(),0);
  await click("End interview");
  await page.getByText("Provisional authorship verdict").waitFor();
  const download=page.waitForEvent("download");
  await click("Download report");
  const stream=await (await download).createReadStream();
  let json="";
  for await(const chunk of stream) json+=chunk;
  assert.equal(JSON.parse(json).turns.length,2);
  await click("All sessions");
  await click("Start");
  await click(/Candidate 01/);
  await click(/^AI-only/);
  await click("Start interview");
  await answer("I don't remember.");
  await click("End interview");
  await click("Ranking");
  await click("Compare reports");
  assert.ok(await page.locator(".boardRow").count()>=2);
  await page.setViewportSize({width:390,height:850});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.setViewportSize({width:1400,height:980});
  await click("Live notes");
  await click("Run demo");
  await page.getByRole("heading",{name:"Notes after question 4"}).waitFor();
  await click("Q2");
  await page.getByText(/Corrected at Q2/).first().waitFor();
  console.log("Live notes replay and correction passed.");
  assert.deepEqual(errors,[]);
  console.log("Passed copilot, source, correction, resume, export, AI-only, ranking and mobile width.");
} catch(e){
  console.log((await page.locator("body").innerText()).slice(-900));
  throw e;
} finally {
  for(const id of ids) await page.request.delete(api+"/session/"+id);
  await browser.close();
}
