import { expect, test } from "@playwright/test";
import { addJob, localDatetime, registerUser, uniqueName } from "./helpers";

test("track research interviews and browse, filter, search and open rounds from the interview hub", async ({ page }) => {
  await registerUser(page);

  // Add a job round as well so Kind = Research filtering has another kind to exclude.
  const company = uniqueName("Hub Job Co");
  await addJob(page, company, "Backend Engineer");
  await page.getByRole("link", { name: new RegExp(company) }).first().click();
  await expect(page.getByRole("heading", { name: company })).toBeVisible();
  const jobPanel = page.locator("[data-slot=card]").filter({ has: page.getByText("Interviews", { exact: true }) });
  await jobPanel.getByRole("button", { name: "Add interview" }).click();
  const jobRoundDialog = page.getByRole("dialog", { name: "Add an interview" });
  await jobRoundDialog.getByLabel("Round").fill("Job coding screen");
  await jobRoundDialog.getByLabel("Questions asked").fill("Implement an LRU cache");
  await jobRoundDialog.getByRole("button", { name: "Add interview" }).click();
  await expect(jobRoundDialog).toBeHidden();

  // Create a research opportunity and open its detail page.
  const researchTitle = uniqueName("Causal ML Fellowship");
  const orgName = uniqueName("ETH Lab");
  await page.goto("/research");
  await page.getByRole("button", { name: "Add opportunity" }).first().click();
  const oppDialog = page.getByRole("dialog", { name: "Add a research opportunity" });
  await oppDialog.getByLabel("Title", { exact: true }).fill(researchTitle);
  await oppDialog.getByLabel("Organization", { exact: true }).fill(orgName);
  await oppDialog.getByRole("button", { name: "Add opportunity" }).click();
  await expect(oppDialog).toBeHidden();

  await page.getByRole("link", { name: new RegExp(researchTitle) }).first().click();
  await expect(page).toHaveURL(/\/research\/[0-9a-f-]+$/);
  const researchUrl = page.url();
  await expect(page.getByRole("heading", { name: researchTitle })).toBeVisible();

  // Add an upcoming research interview round with a meeting link, rating and questions.
  const panel = page.locator("[data-slot=card]").filter({ has: page.getByText("Interviews", { exact: true }) });
  await expect(panel.getByText("No interviews yet.")).toBeVisible();
  await panel.getByRole("button", { name: "Add interview" }).click();
  const dialog = page.getByRole("dialog", { name: "Add an interview" });
  await dialog.getByLabel("Round").fill("PI committee discussion");
  await dialog.getByLabel("Type").selectOption("video");
  await dialog.getByLabel("Date and time").fill(localDatetime(48));
  await dialog.getByLabel("Where").fill("https://meet.example.com/pi-committee");
  await dialog.getByLabel("How it went").selectOption("5");
  const questionText = "How would you design an identifiability test for latent confounders?";
  await dialog.getByLabel("Questions asked").fill(questionText);
  await dialog.getByRole("button", { name: "Add interview" }).click();
  await expect(dialog).toBeHidden();

  await expect(panel.getByText("PI committee discussion")).toBeVisible();
  await expect(panel.getByText("Next", { exact: true })).toBeVisible();
  await expect(panel.getByRole("link", { name: "Join link" })).toHaveAttribute("href", "https://meet.example.com/pi-committee");
  await expect(panel.getByRole("img", { name: "Rated 5 out of 5" })).toBeVisible();
  await expect(page.getByText(/Interview scheduled for/)).toBeVisible();

  // Navigate to the unified interview hub via g then i.
  await page.keyboard.press("g");
  await page.keyboard.press("i");
  await expect(page).toHaveURL(/\/interviews$/);
  await expect(page.getByRole("heading", { name: "Interviews", level: 1 })).toBeVisible();
  // Wait for the list to load so the hidden-question check is meaningful.
  await expect(page.getByRole("heading", { name: "PI committee discussion" })).toBeVisible();
  await expect(page.getByText(questionText)).toBeHidden();

  // Upcoming tab shows the future pending round and its Join link.
  await page.getByRole("tab", { name: "Upcoming" }).click();
  await expect(page).toHaveURL(/view=upcoming/);
  await expect(page.getByRole("heading", { name: "PI committee discussion" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Join link" })).toHaveAttribute("href", "https://meet.example.com/pi-committee");

  // Question bank tab expands recorded questions in full by default.
  await page.getByRole("tab", { name: "Question bank" }).click();
  await expect(page).toHaveURL(/view=questions/);
  await expect(page.getByText(questionText)).toBeVisible();
  await expect(page.getByText("Implement an LRU cache")).toBeVisible();

  // Filter by Kind = Research and search via q.
  await page.getByRole("button", { name: /^Filters/ }).click();
  await page.getByLabel("Kind").selectOption("research");
  await expect(page).toHaveURL(/parent_type=research/);
  await expect(page.getByText("Job coding screen")).toBeHidden();
  await expect(page.getByRole("heading", { name: "PI committee discussion" })).toBeVisible();

  const searchbox = page.getByRole("searchbox");
  // The search is debounced into the URL; wait for the list request that actually carries q.
  const searched = page.waitForResponse((r) => {
    const u = new URL(r.url());
    return u.pathname.endsWith("/api/v1/interviews") && u.searchParams.get("q") === "confounders" && r.ok();
  });
  await searchbox.fill("confounders");
  await expect(page).toHaveURL(/q=confounders/);
  await searched;
  await expect(page.getByRole("heading", { name: "PI committee discussion" })).toBeVisible();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);

  // j focuses the row and Enter opens the parent research opportunity.
  await searchbox.blur();
  await page.keyboard.press("j");
  await expect(page.locator("[data-row]").first()).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(researchUrl);
  await expect(page.getByRole("heading", { name: researchTitle })).toBeVisible();
});
