import { createHash, timingSafeEqual } from "node:crypto";

// Vercel Cron (vercel.json) calls this once a day. It sends a GET, with CRON_SECRET as a Bearer
// token; the API's digest endpoint is a POST, so this passes the call on. It lives outside
// /api/v1/*, which next.config.ts forwards to the API.

// Vercel does not retry a failed cron run, and the API's free plan sleeps when idle, so this keeps
// trying for most of the 300 seconds a function may run. Repeating is safe: the API sends each
// user at most one digest a day.
export const maxDuration = 300;
const GIVE_UP_AFTER_MS = 270_000;
const ATTEMPT_TIMEOUT_MS = 120_000;
const RETRY_DELAY_MS = 5_000;

function sameSecret(given: string, expected: string): boolean {
  const hash = (value: string) => createHash("sha256").update(value).digest();
  return timingSafeEqual(hash(given), hash(expected));
}

export async function GET(request: Request): Promise<Response> {
  const secret = process.env.CRON_SECRET;
  if (!secret) return Response.json({ error: "not_found" }, { status: 404 });
  const authorization = `Bearer ${secret}`;
  if (!sameSecret(request.headers.get("authorization") ?? "", authorization)) {
    return Response.json({ error: "unauthorized" }, { status: 401 });
  }

  const url = `${process.env.API_URL ?? "http://localhost:8000"}/api/v1/internal/digests`;
  const deadline = Date.now() + GIVE_UP_AFTER_MS;
  while (true) {
    let problem: string;
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { Authorization: authorization },
        cache: "no-store",
        signal: AbortSignal.timeout(Math.min(ATTEMPT_TIMEOUT_MS, deadline - Date.now())),
      });
      if (response.ok) {
        const result = await response.json();
        console.log("[digest]", JSON.stringify(result));
        return Response.json(result);
      }
      problem = `the API answered ${response.status}`;
      // A 4xx (a wrong secret, for example) will not fix itself.
      if (response.status < 500) return failed(problem);
    } catch (error) {
      problem = error instanceof Error ? error.message : "the request failed";
    }
    if (Date.now() + RETRY_DELAY_MS >= deadline) return failed(problem);
    console.warn(`[digest] ${problem}; trying again`);
    await new Promise((resolve) => setTimeout(resolve, RETRY_DELAY_MS));
  }
}

// A 502 marks the run as failed in Vercel's cron logs.
function failed(problem: string): Response {
  console.error(`[digest] gave up: ${problem}`);
  return Response.json({ error: "digest_failed" }, { status: 502 });
}
