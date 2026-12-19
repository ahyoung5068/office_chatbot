import * as api from "./services/api.js";
import { appendMessage } from "./components/messages.js";

const $ = selector => document.querySelector(selector);
const messages = $("#messages");
const form = $("#request-form");
const input = $("#request-text");
const template = $("#template");
const result = $("#result");
const submit = $("#submit-request");
const initialPlaceholder = input.placeholder;
let active = null;
let conversationId = null;
let busy = false;
let canSend = false;
let calendarReady = false;
let readOnly = false;
let demoMail = false;
let selfTest = false;
let integrationRequest = null;
let openaiTest = false;
let ready = false;
let leaveFields = [];
const say = (text, citations) => appendMessage(messages, "assistant", text, citations);

function sync() {
  const answering = active?.status === "waiting_input";
  const preview = active?.status === "waiting_confirmation";
  form.hidden = preview || Boolean(integrationRequest);
  template.disabled = !ready || busy || answering;
  submit.disabled = busy;
  input.disabled = busy;
  submit.textContent = busy ? "처리 중…" : answering ? "답변 보내기" : "요청 보내기";
  input.placeholder = answering ? active.summary : initialPlaceholder;
  for (const button of document.querySelectorAll("[data-example], #new-request, #check-connection, #connect-calendar, #result button")) {
    button.disabled = busy || (button.dataset.send === "true" &&
      (!canSend || (active?.draft?.calendar && !calendarReady) ||
       button.dataset.dirty === "true" || (!demoMail && !$("#reviewed-draft")?.checked)));
  }
}

function node(tag, text, parent = result) {
  const item = document.createElement(tag);
  item.textContent = text;
  parent.append(item);
  return item;
}

function action(label, execute, parent = result) {
  const btn = node("button", label, parent);
  btn.className = "secondary";
  btn.type = "button";
  btn.addEventListener("click", event => {
    if (!demoMail && btn.dataset.send && !event.isTrusted) return;
    run(execute);
  });
  return btn;
}

function showLeaveCheck(view) {
  const check = view.leave_check;
  if (!check) return;
  const panel = node("section", "");
  panel.className = "staffing " + check.decision;
  const label = {available:"신청 가능", blocked:"신청 보류", unknown:"확인 필요"};
  node("strong", "가상 팀 일정 · " + label[check.decision] +
    (check.minimum_staff ? " · 최소 근무 " + check.minimum_staff + "명" : ""), panel);
  for (const day of check.days) {
    const short = day.remaining < check.minimum_staff;
    const line = node("p", day.day + "　" + (day.absent.length ? day.absent.join(", ") + " 연차" : "다른 연차자 없음") +
      "　→　" + (day.already_on_leave ? "본인 연차 중복" : "신청 후 " + day.remaining + "명 근무" +
        (short ? " · 인원 부족" : " · 충족")), panel);
    if (short || day.already_on_leave) line.className = "shortage";
  }
  if (view.status !== "waiting_input" || !check.retry_fields.includes("start_date")) return;
  const picker = node("div", "", panel);
  picker.className = "period-picker";
  function dateInput(name, value) {
    const control = node("input", "", node("label", name, picker));
    control.type = "date";
    control.value = value;
    control.required = true;
    return control;
  }
  const start = dateInput("새 시작일", view.fields.start_date);
  const end = dateInput("새 종료일", view.fields.end_date);
  action("기간 변경 후 다시 확인", () => {
    end.min = start.value;
    if (!start.reportValidity() || !end.reportValidity()) return;
    const days = (end.valueAsNumber - start.valueAsNumber) / 86400000 + 1;
    appendMessage(messages, "user", start.value + " ~ " + end.value + " (" + days + "일)로 변경");
    input.value = "";
    return api.respond(view, {action:"edit", edits:{
      start_date:start.value, end_date:end.value, requested_days:days,
    }});
  }, picker);
}

function show(view) {
  active = view;
  conversationId = view.conversation_id;
  const simulated = demoMail && view.mail_result;
  const summary = simulated && view.mail_result.status === "sent" ? "모의 발송을 확인했습니다. 실제 전송은 없습니다." :
    simulated && view.status === "needs_review" ? "모의 발송 결과가 불확실합니다. 재발송 없이 결과를 확인하세요." : view.summary;
  say(summary, view.citations);
  result.hidden = false;
  result.replaceChildren();
  showLeaveCheck(view);
  const stages = {policy_search:"규정 검색", report_create:"신청서 작성", mail_send:"메일 발송", mail_search:"메일 검색"};
  const labels = {waiting_input:"답변 대기", waiting_confirmation:"확인 대기", succeeded:"완료", failed:"실패",
    needs_review:"결과 확인 필요", cancelled:"취소", blocked:"대기", pending:"대기", running:"처리 중"};
  if (view.tasks.length) node("strong", view.tasks.map(t => stages[t.kind] + " · " + labels[t.status]).join("  →  "));
  if (view.tasks.some(t => t.kind === "report_create" && ["waiting_input", "succeeded"].includes(t.status))) {
    const details = node("details", "");
    const count = leaveFields.filter(f => view.fields[f.key] != null).length;
    node("summary", "신청 정보 " + count + " / " + leaveFields.length, details);
    details.open = view.status === "waiting_input" || view.status === "waiting_confirmation";
    const list = node("dl", "", details);
    list.className = "leave-fields";
    for (const field of leaveFields) {
      node("dt", field.label, list);
      const value = view.fields[field.key];
      const cell = node("dd", value ?? "입력 필요", list);
      if (value == null) cell.className = "missing";
    }
  }
  for (const file of view.status === "waiting_input" && !view.draft ? [] : view.artifacts.slice(-1)) {
    const link = node("a", "신청서 열기 · " + file.filename);
    link.href = "/api/artifacts/" + encodeURIComponent(file.artifact_id);
    link.target = "_blank";
    link.rel = "noopener";
  }
  if (view.applied_filter) {
    const f = view.applied_filter;
    const shown = [f.sender && "발신자 " + f.sender, f.date_from && f.date_from + " ~ " + f.date_to,
      f.keyword && "검색어 " + f.keyword].filter(Boolean).join(" · ");
    node("p", (shown || "수신함 전체") + " · 한국 시간 · 최신순" + (view.truncated ? " · 상위 10건" : ""));
  }
  for (const item of view.messages) {
    action(new Date(item.received_at).toLocaleString("ko-KR", {timeZone:"Asia/Seoul"}) + " · " + item.from + " · " + item.subject, async () => {
      const msg = await api.readMessage(view.request_id, item.message_id);
      say(item.subject + "\n" + item.from + "\n\n" + (msg.body_text || "텍스트 본문이 없습니다."));
    });
  }
  if (view.status === "waiting_confirmation") {
    const d = view.draft;
    if (d.calendar) {
      const panel = node("section", "");
      panel.className = "staffing";
      node("strong", "Gmail 발송 후 Google 캘린더에 등록", panel);
      node("p", d.calendar.account + " · 기본 캘린더 · 비공개 종일 일정", panel);
      node("p", d.calendar.title + "　" + d.calendar.start + " ~ " + d.calendar.end + " (종료일 포함)", panel);
      node("small", "일정에는 사유를 넣지 않고 참석자 초대도 보내지 않습니다.", panel);
      if (!calendarReady) node("p", "위의 Google 캘린더 연결을 완료한 뒤 승인해 주세요. 아직 메일은 발송되지 않았습니다.", panel);
    }
    node("p", "받는 사람  " + d.to.join(", ") + "  ·  초안 v" + d.version);
    node("strong", d.subject);
    node("p", d.body_text);
    node("p", "첨부  " + (d.attachments.map(a => a.filename).join(", ") || "없음"));
    if (d.attachments.length && !demoMail) {
      node("p", "HTML 메일에서는 본문 아래에 위 신청서도 표시됩니다. 원본 파일 1개가 함께 첨부됩니다.");
    }
    const edit = node("details", "");
    node("summary", "제목·본문 수정", edit);
    const subject = node("input", "", edit);
    subject.value = d.subject;
    subject.setAttribute("aria-label", "메일 제목");
    const body = node("textarea", "", edit);
    body.rows = 6;
    body.value = d.body_text;
    body.setAttribute("aria-label", "메일 본문");
    action("수정 후 다시 확인", () => api.respond(view, {
      action: "edit", edits: { subject: subject.value, body_text: body.value },
    }), edit);
    if (!canSend) node("p", openaiTest ? "OpenAI 검증 중에는 발송할 수 없습니다. 문안을 확인한 뒤 발송 취소를 누르세요." :
      readOnly ? "조회 전용 서버에서는 발송할 수 없습니다." :
      "Gmail 인증과 발송 권한이 필요합니다. 연결 확인 후 발송할 수 있습니다.");
    let reviewed;
    if (canSend && !demoMail) {
      const label = node("label", "");
      label.className = "review-draft";
      reviewed = node("input", "", label);
      reviewed.type = "checkbox";
      reviewed.id = "reviewed-draft";
      reviewed.addEventListener("change", sync);
      label.append(d.calendar ? "수신자·제목·본문·첨부와 캘린더 계정·일정을 확인하고 두 작업에 동의합니다." :
        (selfTest ? "본인 주소" : "받는 사람") + "와 최신 제목·본문·첨부를 확인했습니다.");
    }
    const send = action(d.calendar ? "최종 승인 · Gmail 발송 후 일정 등록" : selfTest ? "최종 승인 후 내 Gmail로 실제 발송" :
      demoMail ? "최종 확인 후 모의 발송" : "최종 확인 후 발송", () => {
      if (!canSend || (d.calendar && !calendarReady) || (!demoMail && !reviewed?.checked) || subject.value !== d.subject || body.value !== d.body_text) return;
      return api.confirmDraft(view, "confirm");
    });
    send.dataset.send = "true";
    send.className = "";
    const hint = node("p", "수정 후 다시 확인을 눌러 새 초안을 검토하세요.");
    hint.hidden = true;
    edit.addEventListener("input", () => {
      if (reviewed) reviewed.checked = false;
      const dirty = subject.value !== d.subject || body.value !== d.body_text;
      hint.hidden = !dirty;
      send.dataset.dirty = String(dirty);
      sync();
    });
    action(d.calendar ? "발송과 등록 취소" : "발송 취소", () => api.confirmDraft(view, "cancel"));
  } else if (view.status === "waiting_input") {
    action("요청 취소", () => api.respond(view, {action:"cancel"}));
  } else if (view.status === "needs_review") {
    action(demoMail ? "모의 결과 확인" : "보낸편지함에서 결과 확인", () => api.readRequest(view.request_id, true));
  }
  if (view.mail_result?.provider_message_id) node("p", (demoMail ? "모의 처리 ID  " : "Gmail 처리 ID  ") + view.mail_result.provider_message_id);
  if (view.calendar_result && view.draft?.calendar) {
    const plan = view.draft.calendar;
    node("p", plan.title + " · " + plan.start + " ~ " + plan.end + " · " + plan.account);
    if (view.calendar_result.status === "registered") {
      const link = node("a", "Google 캘린더에서 시작일 열기");
      link.href = "https://calendar.google.com/calendar/u/?authuser=" + encodeURIComponent(plan.account) +
        "&date=" + plan.start.replaceAll("-", "") + "&mode=DAY";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    } else if (view.status === "partial") {
      const retry = action("메일 재발송 없이 일정 확인·등록", () => api.retryCalendar(view));
      retry.dataset.send = "calendar";
    }
  }
  action("상태 조회", () => api.readRequest(view.request_id));
}

async function run(execute) {
  if (busy) return;
  busy = true;
  sync();
  try {
    const response = await execute();
    if (response?.request_id) show(response);
  } catch (error) {
    say(error.message);
    if (active && (active.status === "waiting_confirmation" || active.calendar_result || error.status === 409)) {
      try { show(await api.readRequest(active.request_id)); }
      catch { canSend = false; say("요청 상태를 확인할 수 없습니다. 다시 발송하지 말고 상태를 조회하세요."); }
    }
  } finally {
    busy = false;
    sync();
  }
}

function showCalendarStatus(status) {
  calendarReady = status.connected;
  $("#calendar-setup").hidden = !status.enabled;
  $("#calendar-status").textContent = status.message;
  $("#connect-calendar").hidden = status.connected;
  $("#calendar-setup small").hidden = status.connected;
}

async function connect() {
  $("#connection-status").textContent = "서버 확인 중";
  calendarReady = false;
  canSend = false;
  ready = false;
  try {
    const health = await api.checkHealth();
    const items = await api.listTemplates();
    leaveFields = items.find(item => item.template_id === "annual-leave")?.fields ?? [];
    template.replaceChildren(new Option("양식을 선택하세요", ""));
    for (const item of items) template.add(new Option(item.title, item.template_id));
    ready = health.local_services_ready === true;
    const mail = await api.gmailStatus();
    openaiTest = mail.openaiTest === true;
    selfTest = mail.selfTest === true;
    integrationRequest = mail.integrationRequest ?? null;
    canSend = !openaiTest && mail.connected && mail.capabilities.includes("send");
    readOnly = mail.connected && mail.capabilities.includes("read") && !canSend;
    demoMail = canSend && mail.account_ref === "outbox@example.invalid";
    if (canSend && !selfTest && !demoMail) {
      try { showCalendarStatus(await api.calendarStatus()); }
      catch { showCalendarStatus({enabled:true, connected:false, message:"캘린더 연결을 확인하세요."}); }
    }
    $("#connection-status").textContent = selfTest && canSend ? "Gmail 연결됨 · 본인 발송 테스트" :
      demoMail ? "모의 발송 전용 · 실제 전송 없음" :
      readOnly ? "Gmail 연결됨 · 조회 전용" : canSend ? "Gmail 연결됨" : "서버 연결됨 · Gmail 미연결";
    if (integrationRequest) {
      $("#connection-status").textContent = canSend ? "OpenAI · Gmail 본인 발송 검증" : "Gmail 연결 확인 필요";
      $(".intro").hidden = true;
      $("#new-request").hidden = true;
      $("footer").textContent = "시연 자료로 만든 초안 1건입니다. 최종 승인 시 본인 Gmail로 실제 발송됩니다.";
      return await api.readRequest(integrationRequest);
    } else if (openaiTest) {
      $("#connection-status").textContent = "OpenAI 검증 · 모의 수신함";
      $(".composer-footer p").textContent = "요청 시 OpenAI 비용이 발생할 수 있습니다. 가상 정보만 입력하세요.";
      $("footer").textContent = "실제 Gmail 조회·발송 차단 · 정상 종료 시 테스트 자료 정리";
    } else if (selfTest) {
      $(".composer-footer p").textContent = "테스트 자료만 입력하세요. 최종 승인하면 본인 Gmail로 실제 발송됩니다.";
      $("footer").textContent = "OpenAI 사용 안 함 · 서버 정상 종료 시 임시 자료 정리 · Gmail에 보낸 메일은 유지됩니다.";
    } else if (readOnly) {
      $("#mail-search-example").dataset.example = "최근 받은 메일을 찾아줘";
      $(".composer-footer p").textContent = "수신함 조회 전용입니다. 검색 조건은 Gmail로 전송됩니다.";
    }
  } catch {
    $("#connection-status").textContent = ready ? "Gmail 연결 확인 필요" : "서버 연결 확인 필요";
  }
  if (active?.status === "waiting_confirmation") return api.readRequest(active.request_id);
}

function reset(text = "") {
  active = null;
  result.hidden = true;
  result.replaceChildren();
  template.value = "";
  input.value = text;
  sync();
  input.focus();
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const text = input.value.trim();
  if (busy || !text) return;
  appendMessage(messages, "user", text);
  run(async () => {
    const answer = active?.status === "waiting_input";
    const response = answer ? await api.respond(active, {action:"answer", answer:text})
      : await api.submitRequest({text, conversation_id:conversationId, template_id:template.value || null});
    input.value = "";
    template.value = "";
    return response;
  });
});
for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => reset(button.dataset.example));
}
$("#new-request").addEventListener("click", () => reset());
$("#check-connection").addEventListener("click", () => run(connect));
$("#connect-calendar").addEventListener("click", event => {
  if (!event.isTrusted) return;
  run(async () => {
    $("#calendar-status").textContent = "Google 동의 창에서 지정된 계정을 선택해 주세요.";
    try { showCalendarStatus(await api.connectCalendar()); }
    catch (error) {
      showCalendarStatus({enabled:true, connected:false, message:error.message});
      throw error;
    }
    if (active?.status === "waiting_confirmation") return api.readRequest(active.request_id);
  });
});
say("원하는 업무를 입력해 주세요. 연차 규정은 시연용 문서에서 확인합니다.");
async function openReview() {
  const match = /^#review=([a-f0-9]{32})$/.exec(location.hash);
  const existing = await connect();
  if (!match || integrationRequest || selfTest || openaiTest) return existing;
  const view = await api.readRequest(match[1]);
  if (!view.draft?.calendar) throw new Error("연차 일정 검토 요청을 확인해 주세요.");
  return view;
}
window.addEventListener("hashchange", () => {
  if (location.hash.startsWith("#review=")) run(openReview);
});
run(openReview);
