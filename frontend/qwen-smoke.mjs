const origin = process.env.TEST_ORIGIN || "http://127.0.0.1:8091";
import {chromium} from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({channel:"chrome",headless:true});
const page = await browser.newPage();
page.setDefaultTimeout(200000);
const base = origin+"/competition";
let id;
async function click(name){
  await page.getByRole("button",{name,exact:typeof name==="string"}).click();
  await page.locator("[role=status]").waitFor({state:"hidden"});
  if (await page.locator("[role=alert]").count()) throw Error(await page.locator("[role=alert]").innerText());
}
try {
  await page.goto(origin+"#competition");
  await click(/Candidate 04/);
  await click(/^Copilot/);
  await page.getByLabel("Answer evaluator").selectOption("qwen");
  const started=page.waitForResponse(r=>r.url()===base+"/start");
  await click("Start interview");
  id=(await (await started).json()).id;
  const question="In logtally, how does the parse_lines function handle a malformed line?";
  const answers=[
    "In logtally/parser.py parse_lines stops reading on the first ValueError and raises it to the caller. It never increments skipped.",
    "In logtally/parser.py parse_lines catches ValueError when parse_line fails and increments skipped so it can continue reading the other entries."
  ];
  const labels=[];
  for(const answer of answers){
    await page.getByLabel("Suggested question").fill(question);
    await click("Ask question");
    await page.getByLabel("Candidate answer").fill(answer);
    await click("Submit answer");
    const state=await (await page.request.get(base+"/session/"+id)).json();
    const turn=state.turns.at(-1);
    console.log(turn.feedback.engine,turn.feedback.label,turn.feedback.level,turn.source?.path,turn.feedback.assessment);
    labels.push(turn.feedback);
  }
  await page.getByLabel("Suggested question").fill("In Jotter API, how does list_notes implement pagination?");
  await click("Ask question");
  await page.getByLabel("Candidate answer").fill("In list_notes, offset specifies the starting position and limit caps the number of results. It returns the slice found[offset:offset + limit] and the total before pagination.");
  await click("Submit answer");
  const finalState=await (await page.request.get(base+"/session/"+id)).json();
  const last=finalState.turns.at(-1);
  console.log(last.feedback.engine,last.feedback.label,last.source?.path);
  assert.equal(last.feedback.engine,"qwen");
  assert.equal(last.feedback.label,"supported");
  await click("End interview");
  await page.getByText("Provisional authorship verdict").waitFor();
  assert.equal(labels[0].engine,"rules");
  assert.match(labels[0].assessment,/increments skipped/);
  assert.equal(labels[0].level,null);
  assert.equal(await page.locator(".resolved details").count(),1);
  assert.ok(labels[1].level>=1);
} finally {
  if(id) await page.request.delete(base+"/session/"+id);
  await browser.close();
}
