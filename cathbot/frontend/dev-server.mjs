/** Optional local preview. No build dependencies; API requests proxy to loopback only. */
import { createServer, request as proxyRequest } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = path.dirname(fileURLToPath(import.meta.url));
const assets = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/assets/styles.css", ["src/styles.css", "text/css; charset=utf-8"]],
  ["/assets/main.js", ["src/main.js", "text/javascript; charset=utf-8"]],
  ["/assets/services/api.js", ["src/services/api.js", "text/javascript; charset=utf-8"]],
  ["/assets/components/messages.js", ["src/components/messages.js", "text/javascript; charset=utf-8"]],
]);

function sendError(response, status, code, message) {
  if (response.headersSent || response.destroyed) return;
  response.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
  response.end(JSON.stringify({ error: { code, message } }));
}

export function createDevServer({ backendPort = 8000 } = {}) {
  return createServer(async (request, response) => {
    let pathname;
    let search;
    try {
      const parsed = new URL(request.url, "http://127.0.0.1");
      pathname = parsed.pathname;
      search = parsed.search;
    } catch {
      sendError(response, 400, "BAD_URL", "요청 경로를 확인해 주세요.");
      return;
    }

    if (pathname === "/api" || pathname.startsWith("/api/")) {
      const upstream = proxyRequest({
        hostname: "127.0.0.1",
        port: backendPort,
        path: pathname + search,
        method: request.method,
        headers: {
          "Content-Type": request.headers["content-type"] ?? "application/json",
          "Accept": "application/json",
        },
      }, (upstreamResponse) => {
        response.writeHead(upstreamResponse.statusCode ?? 502, {
          "Cache-Control": "no-store",
          "X-Content-Type-Options": "nosniff",
          ...(upstreamResponse.headers["content-security-policy"] ? {"Content-Security-Policy": upstreamResponse.headers["content-security-policy"]} : {}),
          "Content-Type": upstreamResponse.headers["content-type"] ?? "application/json",
        });
        upstreamResponse.on("error", () => response.destroy());
        upstreamResponse.pipe(response);
      });
      upstream.setTimeout(30000, () => upstream.destroy(new Error("upstream timeout")));
      upstream.on("error", () => sendError(
        response, 503, "BACKEND_UNAVAILABLE", "백엔드 서버 연결을 확인해 주세요.",
      ));
      request.on("aborted", () => upstream.destroy());
      request.pipe(upstream);
      return;
    }

    if (!["GET", "HEAD"].includes(request.method)) {
      response.setHeader("Allow", "GET, HEAD");
      sendError(response, 405, "METHOD_NOT_ALLOWED", "요청 방식을 확인해 주세요.");
      return;
    }
    const asset = assets.get(pathname);
    if (!asset) {
      sendError(response, 404, "NOT_FOUND", "요청한 파일을 찾을 수 없습니다.");
      return;
    }
    try {
      const content = await readFile(path.join(root, asset[0]));
      response.writeHead(200, { "Content-Type": asset[1], "X-Content-Type-Options": "nosniff" });
      response.end(request.method === "HEAD" ? undefined : content);
    } catch {
      sendError(response, 404, "NOT_FOUND", "요청한 파일을 찾을 수 없습니다.");
    }
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.FRONTEND_PORT ?? 5173);
  const backendPort = Number(process.env.BACKEND_PORT ?? 8000);
  if (![port, backendPort].every(value => Number.isInteger(value) && value > 0 && value <= 65535)) {
    console.error("포트 설정을 확인해 주세요.");
    process.exitCode = 1;
  } else {
    const server = createDevServer({ backendPort });
    server.on("error", () => { console.error("미리보기 서버를 시작하지 못했습니다."); process.exitCode = 1; });
    server.listen(port, "127.0.0.1", () => console.log(`Frontend preview: http://127.0.0.1:${port}`));
  }
}
