import { expect, test, type Download } from "@playwright/test";
import { PASSWORD, registerUser, uniqueName } from "./helpers";

async function readDownloadText(download: Download): Promise<string> {
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
  }
  return Buffer.concat(chunks).toString("utf-8");
}

test("funnel analytics, palette interview search, JSON/CSV export and account self-deletion", async ({ page }) => {
  const email = await registerUser(page);

  // 1. Create a job with source = Referral & status = offer, add a passed 5-star interview round, and create a research opportunity.
  const company = uniqueName("Consensus Systems");
  await page.goto("/jobs");
  await page.getByRole("button", { name: "Add job" }).first().click();
  const jobDialog = page.getByRole("dialog", { name: "Add a job" });
  await jobDialog.getByLabel("Company", { exact: true }).fill(company);
  await jobDialog.getByLabel("Position", { exact: true }).fill("Distributed Systems Engineer");
  await jobDialog.getByLabel("Status").selectOption("offer");
  await jobDialog.locator("summary", { hasText: /^Role/ }).click();
  await jobDialog.getByLabel("Source").selectOption("referral");
  await jobDialog.getByRole("button", { name: "Add job" }).click();
  await expect(jobDialog).toBeHidden();

  await page.getByRole("link", { name: new RegExp(company) }).first().click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]+$/);
  const jobUrl = page.url();
  await expect(page.getByRole("heading", { name: company })).toBeVisible();

  const interviewsCard = page.locator("[data-slot=card]").filter({ has: page.getByText("Interviews", { exact: true }) });
  await interviewsCard.getByRole("button", { name: "Add interview" }).click();
  const roundDialog = page.getByRole("dialog", { name: "Add an interview" });
  await roundDialog.getByLabel("Round").fill("System design");
  await roundDialog.getByLabel("Type").selectOption("technical");
  await roundDialog.getByLabel("Outcome").selectOption("passed");
  await roundDialog.getByLabel("How it went").selectOption("5");
  await roundDialog.getByLabel("Questions asked").fill("Explain Raft consensus");
  await roundDialog.getByRole("button", { name: "Add interview" }).click();
  await expect(roundDialog).toBeHidden();

  const researchTitle = uniqueName("Distributed Storage Fellowship");
  const orgName = uniqueName("MIT CSAIL");
  await page.goto("/research");
  await page.getByRole("button", { name: "Add opportunity" }).first().click();
  const oppDialog = page.getByRole("dialog", { name: "Add a research opportunity" });
  await oppDialog.getByLabel("Title", { exact: true }).fill(researchTitle);
  await oppDialog.getByLabel("Organization", { exact: true }).fill(orgName);
  await oppDialog.getByRole("button", { name: "Add opportunity" }).click();
  await expect(oppDialog).toBeHidden();

  // 2. Visit /analytics and assert funnel, interview performance and source analytics.
  await page.goto("/analytics");
  await expect(page.getByRole("heading", { name: "Analytics", level: 1 })).toBeVisible();

  const jobFunnelCard = page.locator("[data-slot=card]").filter({ has: page.getByText("Job conversion funnel", { exact: true }) });
  await expect(jobFunnelCard).toBeVisible();
  await expect(jobFunnelCard.getByTestId("funnel-count-total")).toHaveText("1");
  await expect(jobFunnelCard.getByTestId("funnel-count-applied")).toHaveText("1");
  await expect(jobFunnelCard.getByTestId("funnel-count-interviewing")).toHaveText("1");
  await expect(jobFunnelCard.getByTestId("funnel-count-offers")).toHaveText("1");

  const researchFunnelCard = page.locator("[data-slot=card]").filter({ has: page.getByText("Research conversion funnel", { exact: true }) });
  await expect(researchFunnelCard).toBeVisible();
  await expect(researchFunnelCard.getByTestId("funnel-count-total")).toHaveText("1");
  await expect(researchFunnelCard.getByTestId("funnel-count-accepted")).toHaveText("0");

  const interviewCard = page.locator("[data-slot=card]").filter({ has: page.getByText("Interview performance", { exact: true }) });
  await expect(interviewCard).toContainText("100%");
  await expect(interviewCard).toContainText("5.0 / 5");

  const sourceCard = page.locator("[data-slot=card]").filter({ has: page.getByText("Job applications by source", { exact: true }) });
  await expect(sourceCard.getByRole("rowheader", { name: "Referral" })).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);

  // 3. Open Command Palette, search "Raft", and press Enter on the matching interview round to navigate to /jobs/[id].
  await page.keyboard.press("ControlOrMeta+k");
  const paletteInput = page.getByRole("combobox", { name: "Search records, pages and actions" });
  await expect(paletteInput).toBeVisible();
  await paletteInput.fill("Raft");
  const listbox = page.getByRole("listbox", { name: "Results" });
  await expect(listbox.getByText("Interviews", { exact: true })).toBeVisible();
  const interviewOption = listbox.getByRole("option", { name: new RegExp(`System design — .*${company}`) });
  await expect(interviewOption).toHaveAttribute("aria-selected", "true");
  await paletteInput.press("Enter");
  await expect(page).toHaveURL(jobUrl);

  // 4. Visit /settings and download the JSON archive and Jobs CSV.
  await page.goto("/settings");
  await expect(page.getByText("Your profile, password, calendar link, email digest and account data.")).toBeVisible();

  const [jsonDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download JSON archive" }).click(),
  ]);
  expect(jsonDownload.suggestedFilename()).toMatch(/^careerlab-export-\d{4}-\d{2}-\d{2}\.json$/);
  const archive = JSON.parse(await readDownloadText(jsonDownload)) as {
    user: Record<string, unknown>;
    jobs: unknown[];
    research: unknown[];
    interviews: unknown[];
  };
  expect(archive.jobs).toHaveLength(1);
  expect(archive.research).toHaveLength(1);
  expect(archive.interviews).toHaveLength(1);
  expect(archive.user.email).toBe(email);
  expect(archive.user.password_hash).toBeUndefined();
  expect(archive.user.token_version).toBeUndefined();
  expect(archive.user.calendar_token_hash).toBeUndefined();

  const [csvDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Jobs CSV" }).click(),
  ]);
  expect(csvDownload.suggestedFilename()).toMatch(/^careerlab-jobs-\d{4}-\d{2}-\d{2}\.csv$/);
  const csvText = await readDownloadText(csvDownload);
  const headerLine = csvText.replace(/^\ufeff/, "").split(/\r?\n/)[0];
  expect(headerLine).toBe(
    "company_name,position_title,status,priority,job_type,employment_type,location,salary_min,salary_max,pay_period,source,application_date,deadline,start_date,end_date,visa_sponsorship,academic_credit,job_url,notes,created_at",
  );
  expect(csvText).toContain(company);
  expect(csvText).toMatch(/referral/i);

  // 5. Delete account: needs the password; wrong email or password fail with 422, then it deletes and redirects to /login.
  await page.getByRole("button", { name: "Delete account..." }).click();
  const deleteDialog = page.getByRole("dialog", { name: "Delete your account?" });
  await expect(deleteDialog).toBeVisible();
  await expect(deleteDialog.getByText(email)).toBeVisible();

  const submitDelete = () => deleteDialog.getByRole("button", { name: "Permanently delete account" }).click();
  const emailField = deleteDialog.getByLabel("Confirm your email");
  const passwordField = deleteDialog.getByLabel("Password", { exact: true });

  // The password is required before anything reaches the server.
  await emailField.fill(email);
  await submitDelete();
  await expect(deleteDialog.getByText(/^Enter your password/)).toBeVisible();

  await emailField.fill("wrong-account@example.com");
  await passwordField.fill(PASSWORD);
  await submitDelete();
  await expect(deleteDialog.getByText("Email address does not match your account")).toBeVisible();

  await emailField.fill(email);
  await passwordField.fill("not-the-password");
  await submitDelete();
  await expect(deleteDialog.getByText("Password is incorrect")).toBeVisible();

  await passwordField.fill(PASSWORD);
  await submitDelete();
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText("Invalid email or password")).toBeVisible();
});
