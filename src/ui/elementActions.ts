/**
 * TestHub UI Engine — Element Actions (keyword layer)
 *
 * ⚠ See the alignment note at the top of browserActions.ts. The Salesforce
 * accelerator deleted its `ElementUtil.ts` in commit 44b01f9 (24 Jul) and moved
 * to page objects; this file is TestHub-Studio-owned scaffolding for the generic
 * Web UI engine, not a mirror of the team's current design.
 *
 * Contract rule still holds: generated specs call these keywords only, so the
 * implementation can be replaced without touching a single generated test.
 *
 * Every keyword takes a *locator string* rather than a Playwright Locator, so
 * the Studio can emit them from a plain step table and a non-coder can read
 * the resulting spec.
 */

import { expect, Locator } from '@playwright/test';
import { getPage } from './browserActions';

/** Default per-keyword wait. Overridable per call for slow enterprise apps. */
export const DEFAULT_TIMEOUT = 15_000;

/**
 * Resolve a locator string. Supports the forms a tester will actually type:
 *   "#id"  ".class"  "//xpath"  "css=…"  "text=…"  "role=button[name=Save]"
 * Anything starting with "//" or "(" is treated as XPath, matching Selenium
 * and Robot habits — that is the muscle memory this layer has to respect.
 */
export function resolve(locator: string): Locator {
  const page = getPage();
  const l = locator.trim();
  if (l.startsWith('//') || l.startsWith('(')) return page.locator(`xpath=${l}`);
  return page.locator(l);
}

export async function click(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).click({ timeout });
}

export async function doubleClick(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).dblclick({ timeout });
}

export async function fill(locator: string, value: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).fill(value, { timeout });
}

/** Clears then types character by character — for fields with keystroke handlers. */
export async function type(locator: string, value: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  const el = resolve(locator);
  await el.click({ timeout });
  await el.fill('', { timeout });
  await el.pressSequentially(value, { delay: 20 });
}

export async function clear(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).fill('', { timeout });
}

export async function check(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).check({ timeout });
}

export async function uncheck(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).uncheck({ timeout });
}

export async function selectOption(locator: string, value: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).selectOption(value, { timeout });
}

export async function hover(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).hover({ timeout });
}

export async function pressKey(key: string): Promise<void> {
  await getPage().keyboard.press(key);
}

export async function uploadFile(locator: string, filePath: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).setInputFiles(filePath, { timeout });
}

export async function getText(locator: string, timeout = DEFAULT_TIMEOUT): Promise<string> {
  return (await resolve(locator).textContent({ timeout })) ?? '';
}

export async function getValue(locator: string, timeout = DEFAULT_TIMEOUT): Promise<string> {
  return resolve(locator).inputValue({ timeout });
}

export async function isVisible(locator: string): Promise<boolean> {
  return resolve(locator).isVisible();
}

export async function waitForVisible(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).waitFor({ state: 'visible', timeout });
}

export async function waitForHidden(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await resolve(locator).waitFor({ state: 'hidden', timeout });
}

// ───────────────────────── assertions ─────────────────────────
// Kept in the same layer so a generated spec has exactly two imports.

export async function expectVisible(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toBeVisible({ timeout });
}

export async function expectHidden(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toBeHidden({ timeout });
}

export async function expectText(locator: string, expected: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toContainText(expected, { timeout });
}

export async function expectValue(locator: string, expected: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toHaveValue(expected, { timeout });
}

export async function expectEnabled(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toBeEnabled({ timeout });
}

export async function expectDisabled(locator: string, timeout = DEFAULT_TIMEOUT): Promise<void> {
  await expect(resolve(locator)).toBeDisabled({ timeout });
}

export async function expectTitle(expected: string): Promise<void> {
  await expect(getPage()).toHaveTitle(new RegExp(escapeRegExp(expected)));
}

export async function expectUrlContains(fragment: string): Promise<void> {
  await expect(getPage()).toHaveURL(new RegExp(escapeRegExp(fragment)));
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
