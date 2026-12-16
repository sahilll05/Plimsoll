import { expect, test } from "@playwright/test";

test("loads fraud example in Pyodide, asserts FAIL verdict, export works, and zero data egress", async ({
  page,
}) => {
  const disallowedRequests: string[] = [];
  const uploadRequests: string[] = [];

  page.on("request", (req) => {
    const url = req.url();
    if (req.method() !== "GET") {
      uploadRequests.push(`${req.method()} ${url}`);
    }
    const isLocal =
      url.startsWith("http://127.0.0.1:4173") ||
      url.startsWith("blob:") ||
      url.startsWith("data:");
    const isPinnedPyodide = url.startsWith("https://cdn.jsdelivr.net/pyodide/v0.27.5/");
    if (!isLocal && !isPinnedPyodide) {
      disallowedRequests.push(`${req.method()} ${url}`);
    }
  });

  await page.goto("/");
  await expect(page.getByText(/Privacy by design/i)).toBeVisible();

  // Wait for Pyodide worker to initialize and install the local releasegate wheel
  await expect(page.getByText(/Python ready \(releasegate v0\.1\.0\)/)).toBeVisible({
    timeout: 120_000,
  });

  await page.getByTestId("quick-fraud-fail").click();

  // Real Pyodide wheel evaluates 8,000 rows and displays Verdict: FAIL
  const banner = page.getByTestId("verdict-banner");
  await expect(banner).toBeVisible({ timeout: 90_000 });
  await expect(banner).toContainText("Verdict: FAIL");

  // Verify zero non-GET uploads or disallowed external requests occurred
  expect(uploadRequests).toEqual([]);
  expect(disallowedRequests).toEqual([]);

  // Verify JSON download trigger works locally
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "JSON" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("report.json");
});
