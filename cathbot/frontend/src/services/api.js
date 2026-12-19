export class ApiError extends Error {
  constructor(message, code, status) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function request(path, options = {}) {
  const controller = new AbortController();
  // 업무 분류, 규정, 신청 정보, 메일 초안에 각 5초와 전송 여유를 둔다.
  const workflow = options.method === "POST" && path.startsWith("/api/requests");
  const consent = path === "/api/calendar/connection" && options.method === "POST";
  const timeout = setTimeout(() => controller.abort(), consent ? 185000 :
    path.includes("/calendar") || path.endsWith("/confirmation") ? 90000 : workflow ? 35000 : 12000);
  try {
    const response = await fetch(path, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
      signal: controller.signal,
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      throw new ApiError(
        payload?.error?.message ?? "요청을 처리하지 못했습니다.",
        payload?.error?.code ?? "HTTP_ERROR",
        response.status,
      );
    }
    if (path === "/api/mail/connection" && response.headers.get("X-Office-Self-Test") === "1") {
      const prepared = response.headers.get("X-Office-Integration");
      return { ...payload, selfTest: true,
        ...(/^[0-9a-f]{32}$/.test(prepared) && {integrationRequest: prepared}) };
    }
    if (path === "/api/mail/connection" && response.headers.get("X-Office-OpenAI-Test") === "1") {
      return { ...payload, openaiTest: true };
    }
    return payload;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError("서버 연결을 확인해 주세요.", "NETWORK_ERROR", 0);
  } finally {
    clearTimeout(timeout);
  }
}

export const checkHealth = () => request("/api/health");
export const listTemplates = () => request("/api/templates");
export const submitRequest = (payload) => request("/api/requests", {
  method: "POST",
  body: JSON.stringify(payload),
});

const post = (path, payload) => request(path, { method: "POST", body: JSON.stringify(payload) });
export const gmailStatus = () => request("/api/mail/connection");
export const calendarStatus = () => request("/api/calendar/connection");
export const connectCalendar = () => request("/api/calendar/connection", {
  method:"POST", headers:{"X-Office-Connect":"calendar"},
});
export const retryCalendar = state => post("/api/requests/" + encodeURIComponent(state.request_id) + "/calendar",
  {expected_revision:state.revision});
export const readRequest = (id, review = false) =>
  request("/api/requests/" + encodeURIComponent(id) + (review ? "?review=true" : ""));
export const respond = (state, payload) => post("/api/requests/" + encodeURIComponent(state.request_id) + "/responses",
  { ...payload, expected_revision: state.revision });
export const confirmDraft = (state, decision) =>
  post("/api/mail/drafts/" + encodeURIComponent(state.draft.draft_id) + "/confirmation", {
    request_id: state.request_id, decision, displayed_version: state.draft.version,
    displayed_fingerprint: state.draft.content_fingerprint,
    ...(decision === "confirm" && state.draft.calendar ? {approve_calendar:true} : {}),
  });
export const readMessage = (id, mid) =>
  request("/api/requests/" + encodeURIComponent(id) + "/messages/" + encodeURIComponent(mid));
