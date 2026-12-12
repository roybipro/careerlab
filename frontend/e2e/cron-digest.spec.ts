import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { expect, test } from "@playwright/test";
import { GET } from "../app/api/cron/digest/route";

// Calls the route handler directly against a stand-in API: the test stack has no CRON_SECRET.
const SECRET = "cron-secret-for-tests";
const RESULT = { sent: 1, skipped: 0, failed: 0 };

let api: Server;
let calls: string[];
let statuses: number[];
const saved = { CRON_SECRET: process.env.CRON_SECRET, API_URL: process.env.API_URL };

function restore(name: keyof typeof saved) {
  if (saved[name] === undefined) delete process.env[name];
  else process.env[name] = saved[name];
}

test.beforeEach(async () => {
  calls = [];
  statuses = [];
  api = createServer((request, response) => {
    calls.push(`${request.method} ${request.url} ${request.headers.authorization}`);
    response.writeHead(statuses.shift() ?? 200, { "Content-Type": "application/json" });
    response.end(JSON.stringify(RESULT));
  });
  await new Promise<void>((resolve) => api.listen(0, "127.0.0.1", resolve));
  process.env.API_URL = `http://127.0.0.1:${(api.address() as AddressInfo).port}`;
  process.env.CRON_SECRET = SECRET;
});

test.afterEach(async () => {
  await new Promise((resolve) => api.close(resolve));
  restore("CRON_SECRET");
  restore("API_URL");
});

function cronRequest(authorization?: string) {
  return new Request("http://localhost/api/cron/digest", { headers: authorization ? { authorization } : {} });
}

test("the cron route passes the run on to the API", async () => {
  const response = await GET(cronRequest(`Bearer ${SECRET}`));
  expect(response.status).toBe(200);
  expect(await response.json()).toEqual(RESULT);
  expect(calls).toEqual([`POST /api/v1/internal/digests Bearer ${SECRET}`]);
});

test("the cron route refuses callers without the secret", async () => {
  expect((await GET(cronRequest())).status).toBe(401);
  expect((await GET(cronRequest("Bearer wrong"))).status).toBe(401);
  delete process.env.CRON_SECRET;
  expect((await GET(cronRequest("Bearer undefined"))).status).toBe(404);
  expect(calls).toEqual([]);
});

test("the cron route retries while the API wakes up, but not when the API refuses", async () => {
  statuses = [503];
  expect((await GET(cronRequest(`Bearer ${SECRET}`))).status).toBe(200);
  expect(calls).toHaveLength(2);

  calls = [];
  statuses = [401];
  expect((await GET(cronRequest(`Bearer ${SECRET}`))).status).toBe(502);
  expect(calls).toHaveLength(1);
});
