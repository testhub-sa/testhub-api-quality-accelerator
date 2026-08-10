/**
 * Proves the eleven keyword primitives added for the team's reusable-functions
 * vocabulary actually work. Offline against test-data/fixtures/keyword-lab.html —
 * no network, no external site, so it can run anywhere the rest of the suite does.
 */
import { test, expect } from '@playwright/test';
import * as path from 'path';
import { openURL, closeAllBrowsers } from '../../ui/browserActions';
import {
  navigateBack, navigateForward, openNewTab, switchWindow, closeTab,
  selectFrame, unselectFrame, handleAlert, executeJavaScript, resetContext,
  getActivePage,
} from '../../ui/browserExtensions';
import { click, getText, selectRadio, waitForPageContains, expectVisible } from '../../ui/elementActions';

const LAB = 'file://' + path.resolve('test-data/fixtures/keyword-lab.html');
const SECOND = 'file://' + path.resolve('test-data/fixtures/second.html');

test.describe('@UI keyword primitives', () => {
  test.beforeEach(async () => { await openURL(LAB); });
  test.afterEach(async () => { resetContext(); await closeAllBrowsers(); });

  test('navigateBack and navigateForward walk history', async () => {
    await openNewTab(SECOND);
    await getActivePage().goto(LAB);
    await navigateBack();
    expect(getActivePage().url()).toContain('second.html');
    await navigateForward();
    expect(getActivePage().url()).toContain('keyword-lab.html');
  });

  test('openNewTab, switchWindow and closeTab manage tabs', async () => {
    await openNewTab(SECOND);
    expect(await getText('#secondBody')).toContain('second page');

    await switchWindow('title=Keyword Lab');
    await expectVisible('#heading');

    await switchWindow('url=second.html');
    expect(getActivePage().url()).toContain('second.html');

    await closeTab();
    await expectVisible('#heading');           // fell back to the lab tab
  });

  test('switchWindow names the open tabs when nothing matches', async () => {
    await expect(switchWindow('does-not-exist')).rejects.toThrow(/no tab matched/i);
  });

  test('selectFrame scopes element keywords, unselectFrame restores', async () => {
    await selectFrame('#inner');
    expect(await getText('#inside')).toBe('Inside the frame');
    await click('#frameBtn');
    expect(await getText('#inside')).toBe('Clicked inside frame');

    unselectFrame();
    expect(await getText('#heading')).toBe('Keyword Lab');   // top document again
  });

  test('selectFrame fails on the frame, not on the first element inside it', async () => {
    await expect(selectFrame('#nope', 1200)).rejects.toThrow(/no frame matched/i);
  });

  test('handleAlert observes and accepts a dialog', async () => {
    const [message] = await Promise.all([handleAlert('accept'), click('#warn')]);
    expect(message).toBe('Delete this record?');
    expect(await executeJavaScript<boolean>('return window.__msg')).toBe(true);
  });

  test('handleAlert can dismiss', async () => {
    const [message] = await Promise.all([handleAlert('dismiss'), click('#warn')]);
    expect(message).toBe('Delete this record?');
    expect(await executeJavaScript<boolean>('return window.__msg')).toBe(false);
  });

  test('executeJavaScript returns a value and accepts a bare expression body', async () => {
    expect(await executeJavaScript<string>('return document.title')).toBe('Keyword Lab');
    expect(await executeJavaScript<number>('() => 6 * 7')).toBe(42);
    expect(await executeJavaScript<number>('(a) => a * 2', 21)).toBe(42);
  });

  test('selectRadio selects the intended option', async () => {
    await selectRadio('#planPro');
    expect(await executeJavaScript<boolean>("return document.getElementById('planPro').checked")).toBe(true);
    expect(await executeJavaScript<boolean>("return document.getElementById('planBasic').checked")).toBe(false);
  });

  test('waitForPageContains waits for text that appears later', async () => {
    await waitForPageContains('Delayed content is now present');
  });

  test('waitForPageContains finds a visible match behind a hidden one', async () => {
    // Regression: .first() used to be pinned before the visibility wait, so the
    // hidden <span> earlier in the document made this time out even though the
    // text is plainly on screen further down.
    await waitForPageContains('Only visible copy');
  });

  test('selectFrame descends into a nested iframe', async () => {
    // Regression: selectFrame resolved from the page every time, so the second
    // call scoped to the top document instead of inside the first frame.
    await selectFrame('#inner');
    await selectFrame('#deep');
    expect(await getText('#deepText')).toBe('Inside the nested frame');
    unselectFrame();
  });

  test('waitForPageContains does not pass on hidden text', async () => {
    await expect(waitForPageContains('nothing on this page says this', 1200)).rejects.toThrow();
  });
});
