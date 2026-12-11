// HOME acceptance of the packaged Client. The parent owns both disposable Managers.
import assert from "node:assert/strict";
import {chromeSession} from "./browser_qa_helpers.mjs";

const [url, profile] = process.argv.slice(2);
const browser = await chromeSession(url, profile);
try {
  await browser.until(`[...document.querySelectorAll("article.manager")].filter(card =>
    card.querySelectorAll("[data-telemetry-expiry]").length >= 2).length === 2`);
  const cards = await browser.evaluate(`[...document.querySelectorAll("article.manager")].map(card => ({
    name: card.querySelector(".manager-name").textContent,
    labels: [...card.querySelectorAll("[data-telemetry-expiry]")].map(item => item.textContent)
  }))`);
  assert.deepEqual(cards.map(card=>card.name).sort(), ["Telemetry test 0","Telemetry test 1"]);
  assert.ok(cards.every(card=>card.labels.some(label=>label.includes("CPU")) &&
    card.labels.some(label=>label.includes("GiB"))));
  assert.deepEqual(browser.errors, []);
  console.log("Two distinct packaged Manager cards with measured CPU and GPU: PASS");
} finally {
  await browser.close();
}
