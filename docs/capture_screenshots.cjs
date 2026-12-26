// Run against a dedicated instance. Opening the sample replaces its active document.
const { chromium } = require("playwright");
const { join } = require("node:path");

async function capture() {
  const port = Number(process.argv[2]);
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error("Pass the port of a disposable local PDF session.");
  }
  const folder = join(__dirname, "ui");
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 900 },
    });
    await page.goto("http://127.0.0.1:" + port);
    await page.getByText("Open a document", { exact: true }).first().waitFor();
    await page
      .locator('input[type="file"]')
      .first()
      .setInputFiles(join(folder, "studio-sample.pdf"));
    await page.locator(".thumb").first().click();
    await page.getByText(/3 pages · 1 selected/).waitFor();
    for (const [tab, name] of [
      ["Organize", "studio"],
      ["Insert", "add"],
      ["Document", "document"],
      ["Convert & export", "export"],
      ["Find", "chat"],
    ]) {
      await page.getByRole("tab", { name: tab, exact: true }).click();
      if (tab === "Find") {
        await page.getByText("Load document text", { exact: true }).click();
        await page
          .getByRole("textbox", { name: "Find", exact: true })
          .fill("workspace");
        await page.waitForFunction(() =>
          /workspace/i.test(document.querySelector("textarea")?.value),
        );
      }
      await page.mouse.move(1, 1);
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all(Array.from(document.images, (img) => img.decode()));
      });
      await page.screenshot({
        path: join(folder, name + ".png"),
        animations: "disabled",
      });
    }
  } finally {
    await browser.close();
  }
}
capture().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
