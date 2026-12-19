import test from "node:test";
import assert from "node:assert/strict";
import { submitRequest, respond, confirmDraft, readRequest, gmailStatus, retryCalendar, connectCalendar } from "../src/services/api.js";

test("only the isolated OpenAI server advertises the mock inbox mode", async (t) => {
  const data = {connected:false, capabilities:[]};
  const headers = new Headers();
  t.mock.method(globalThis, "fetch", async () => Response.json(data, {headers}));
  assert.deepEqual(await gmailStatus(), data);
  headers.set("X-Office-OpenAI-Test", "1");
  assert.deepEqual(await gmailStatus(), {...data, openaiTest:true});
});

const state = { request_id: "r1", revision: 4,
  draft: {draft_id: "d1", version: 2, content_fingerprint: "f2"} };

test("calendar approval is bound to the draft and retry only calls calendar", async t => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (path, options) => {
    calls.push([path, JSON.parse(options.body || "{}"), options.headers]);
    return Response.json({});
  });
  const view = {...state, draft:{...state.draft, calendar:{title:"연차"}}};
  await confirmDraft(view, "confirm");
  await confirmDraft(view, "cancel");
  await retryCalendar(view);
  await connectCalendar();
  assert.equal(calls[0][1].approve_calendar,true);
  assert.equal(calls[1][1].approve_calendar,undefined);
  assert.deepEqual(calls[2].slice(0,2),["/api/requests/r1/calendar",{expected_revision:4}]);
  assert.equal(calls[3][2]["X-Office-Connect"],"calendar");
});

test("only the self-test server can restore a prepared integration preview", async (t) => {
  const id = "a".repeat(32);
  const headers = new Headers({"X-Office-Integration": id});
  t.mock.method(globalThis, "fetch", async () => Response.json({}, {headers}));
  assert.deepEqual(await gmailStatus(), {});
  headers.set("X-Office-Self-Test", "1");
  assert.deepEqual(await gmailStatus(), {selfTest: true, integrationRequest: id});
  headers.set("X-Office-Integration", "../invalid");
  assert.deepEqual(await gmailStatus(), {selfTest: true});
});

test("a reply uses the existing request ID and revision, never a new request", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    calls.push([url, JSON.parse(init.body)]);
    return Response.json(state);
  });
  const first = await submitRequest({text:"연차 신청서"});
  await respond(first, {action:"answer", answer:"개인 일정"});
  assert.deepEqual(calls, [
    ["/api/requests", {text:"연차 신청서"}],
    ["/api/requests/r1/responses", {action:"answer", answer:"개인 일정", expected_revision:4}],
  ]);
});

test("a failed confirmation is not resent, review only reads the original request", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    calls.push([url, init.body && JSON.parse(init.body)]);
    if (init.method === "POST") throw new Error("timeout");
    return Response.json(state);
  });
  await assert.rejects(confirmDraft(state,"confirm"), {code:"NETWORK_ERROR"});
  await readRequest("r1",true);
  assert.deepEqual(calls, [
    ["/api/mail/drafts/d1/confirmation", {request_id:"r1", decision:"confirm", displayed_version:2,
      displayed_fingerprint:"f2"}],
    ["/api/requests/r1?review=true", undefined],
  ]);
});
