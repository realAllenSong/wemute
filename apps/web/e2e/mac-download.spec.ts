import type { Page, Route } from "@playwright/test";
import { MAC_DOWNLOAD_URL } from "../src/data/mac";
import { expect, test } from "./helpers";

// The Mac download button picks a mirror by region (MacPromo.astro).
const R2_JSON = "https://dl.entropinia.com/wemute/latest.json";
const MS_BASE = "https://modelscope.cn/models/oulasong/Wemute-Releases/resolve/master/";
const MS_JSON = `${MS_BASE}latest.json`;
const R2_DMG = "https://dl.entropinia.com/wemute/v0.9.1/Wemute.dmg";
const MS_DMG = `${MS_BASE}v0.9.1/Wemute.dmg`;
const SHA = "c18a23c00b9f4dbdb83304d9bddd2b43dc2d7f6bea6bb5036d93c3cac98b38a6";

type Answer = { url: string; sha256?: string } | "down" | "hang";

function manifest(dmg: { url: string; sha256?: string }) {
  return JSON.stringify({
    tag: "v0.9.1",
    assets: {
      "Wemute-0.9.1-macos-arm64.zip": { url: dmg.url.replace("Wemute.dmg", "Wemute-0.9.1-macos-arm64.zip"), size: 1, sha256: SHA },
      "Wemute.dmg": { url: dmg.url, size: 1, ...(dmg.sha256 === undefined ? {} : { sha256: dmg.sha256 }) },
    },
  });
}

/** Serve both latest.json files; returns which ones the page asked for. */
async function mirrors(page: Page, r2: Answer, ms: Answer) {
  const asked: string[] = [];
  if ((r2 === "down" || ms === "down") && !test.info().annotations.some((note) => note.type === "allowed-console")) {
    // Chrome logs the failed request itself; that is the case under test.
    test.info().annotations.push({ type: "allowed-console", description: "status of 503" });
  }
  const serve = (name: string, answer: Answer) => async (route: Route) => {
    asked.push(name);
    if (answer === "hang") return; // never answers
    if (answer === "down") return route.fulfill({ status: 503, headers: { "access-control-allow-origin": "*" }, body: "" });
    return route.fulfill({
      status: 200,
      headers: { "access-control-allow-origin": "*", "content-type": "application/json" },
      body: manifest(answer),
    });
  };
  await page.route(R2_JSON, serve("r2", r2));
  await page.route(MS_JSON, serve("ms", ms));
  return asked;
}

// The top-right button and the Mac panel must always agree, so equal links count once.
const hrefs = (page: Page) => page.locator("a[data-dl]").evaluateAll((links) => [...new Set(links.map((a) => (a as HTMLAnchorElement).href))]);

async function expectDownload(page: Page, url: string) {
  await expect.poll(() => hrefs(page), { timeout: 12_000 }).toEqual([url]);
}

test.describe("in mainland China", () => {
  test.use({ timezoneId: "Asia/Shanghai" });

  test("downloads from ModelScope", async ({ page }) => {
    const asked = await mirrors(page, { url: R2_DMG, sha256: SHA }, { url: MS_DMG, sha256: SHA });
    await page.goto("/zh");
    await expectDownload(page, MS_DMG);
    expect(asked).toEqual(["ms"]);
  });

  test("falls back to R2 when ModelScope is down", async ({ page }) => {
    await mirrors(page, { url: R2_DMG, sha256: SHA }, "down");
    await page.goto("/zh/mac");
    await expectDownload(page, R2_DMG);
  });

  test("falls back to R2 when ModelScope does not answer within 5 s", async ({ page }) => {
    await mirrors(page, { url: R2_DMG, sha256: SHA }, "hang");
    await page.goto("/zh");
    await page.waitForTimeout(3_000);
    expect(await hrefs(page)).toEqual([MAC_DOWNLOAD_URL]);
    await expectDownload(page, R2_DMG);
  });

  test("ignores a ModelScope file without a sha256 or on another host", async ({ page }) => {
    await mirrors(page, { url: R2_DMG, sha256: SHA }, { url: MS_DMG });
    await page.goto("/zh");
    await expectDownload(page, R2_DMG);

    await page.unrouteAll();
    await mirrors(page, { url: R2_DMG, sha256: SHA }, { url: "https://evil.example/Wemute.dmg", sha256: SHA });
    await page.reload();
    await expectDownload(page, R2_DMG);
  });

  test("keeps GitHub when both mirrors are down", async ({ page }) => {
    const asked = await mirrors(page, "down", "down");
    await page.goto("/zh");
    await expect.poll(() => asked.length).toBe(2);
    await page.waitForTimeout(500);
    expect(await hrefs(page)).toEqual([MAC_DOWNLOAD_URL]);
  });
});

test.describe("elsewhere", () => {
  test.use({ timezoneId: "America/New_York" });

  test("downloads from R2 and never asks ModelScope", async ({ page }) => {
    const asked = await mirrors(page, { url: R2_DMG, sha256: SHA }, { url: MS_DMG, sha256: SHA });
    await page.goto("/");
    await expectDownload(page, R2_DMG);
    expect(asked).toEqual(["r2"]);
  });

  test("keeps GitHub when R2 is down", async ({ page }) => {
    const asked = await mirrors(page, "down", { url: MS_DMG, sha256: SHA });
    await page.goto("/mac");
    await expect.poll(() => asked).toEqual(["r2"]);
    await page.waitForTimeout(500);
    expect(await hrefs(page)).toEqual([MAC_DOWNLOAD_URL]);
  });

  test("ignores an R2 file outside the Wemute folder", async ({ page }) => {
    await mirrors(page, { url: "https://dl.entropinia.com/other/Wemute.dmg", sha256: SHA }, { url: MS_DMG, sha256: SHA });
    await page.goto("/");
    await page.waitForTimeout(1_000);
    expect(await hrefs(page)).toEqual([MAC_DOWNLOAD_URL]);
  });
});

test("the FAQ names both mirrors and GitHub as backup", async ({ page }) => {
  await page.goto("/mac");
  await expect(page.locator("body")).toContainText("Downloads come from our mirrors (ModelScope in mainland China, dl.entropinia.com elsewhere), with GitHub Releases as backup.");
  await page.goto("/zh/mac");
  await expect(page.locator("body")).toContainText("下载走镜像：国内用魔搭，其他地区用 dl.entropinia.com；GitHub Releases 作为备用。");
});

test("GitHub and the Mac download are in sight at the top right of every kind of page", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  for (const path of ["/", "/zh", "/zh/heic-to-jpg", "/about"]) {
    await page.goto(path);
    const bar = page.locator(".actionbar");
    await expect(bar.locator("a[data-dl]")).toBeInViewport();
    await expect(bar.locator('a[href="https://github.com/realAllenSong/wemute"]')).toBeInViewport();
    const box = (await bar.locator("a[data-dl]").boundingBox())!;
    expect(box.y).toBeLessThan(60);
    expect(box.x).toBeGreaterThan(900);
    await page.evaluate(() => window.scrollTo(0, 600));
    await expect(bar.locator("a[data-dl]")).toBeInViewport();
  }
});

test("the phone bar fits and opens the Mac page", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await page.locator(".topbar .actions__get").click();
  await expect(page).toHaveURL(/\/mac\/?$/);
});
