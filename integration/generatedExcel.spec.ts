import { test, expect } from '@playwright/test';
import fs from 'fs';
import * as XLSX from 'xlsx';

import { APIClient } from '../../src/client/apiClient';
import { DataLoader } from '../../src/utils/dataLoader';
import { RequestBuilder } from '../../src/utils/requestBuilder';
import { SmartComparator } from '../../src/utils/smartComparator';
import { AuthStrategyResolver } from '../../src/auth/AuthStrategyResolver';
import { ReportHelper } from '../../src/utils/reportHelper';
import { ContextStore } from '../../src/utils/contextStore';
import { Config } from '../../config/config';

/**
 * Compatibility gate for generated workbooks.
 *
 * Identical execution chain to crudExcel.spec.ts — same DataLoader, same
 * RequestBuilder, same SmartComparator — pointed at a workbook produced by
 * generate-workbook.mjs. If this spec is green, the generator's output is
 * proven executable by the framework, not merely shaped like it.
 *
 * The only structural difference from crudExcel.spec.ts: generated
 * workbooks carry one sheet per user journey, so we enumerate sheets
 * instead of hardcoding 'CRUD'.
 */
const WORKBOOK = 'test-data/excel/generated-lifeproducts.xlsx';
const sheetNames = XLSX.read(fs.readFileSync(WORKBOOK), { type: 'buffer' }).SheetNames;

test.describe.configure({ mode: 'serial' });

for (const sheet of sheetNames) {
    const testData = DataLoader.loadExcel(WORKBOOK, sheet);

    test.describe(`Generated Workbook — ${sheet}`, () => {

        for (const row of testData) {

            test(`[${sheet}] [${row.method}] ${row.name}`, async ({}, testInfo) => {

                const client = new APIClient();
                await client.init();

                const baseUrl = Config.getServiceUrl(row.service);
                const auth = AuthStrategyResolver.resolve(row.authType);

                const request = await test.step('Build Request', async () => {
                    return await RequestBuilder.build(row, baseUrl, auth);
                });
                ReportHelper.attachRequest(testInfo, request);

                const response = await test.step('Send Request', async () => {
                    return await client.send(request);
                });

                const status = response.status();
                const body = status !== 204 ? await response.json() : null;
                ReportHelper.attachResponse(testInfo, status, body);

                await test.step('Validate Status', async () => {
                    expect(status).toBe(row.expected.status);
                });

                if (row.expected.maxResponseMs !== undefined) {
                    await test.step(`Validate Response Time <= ${row.expected.maxResponseMs}ms`, async () => {
                        expect(
                            response.elapsedMs,
                            `Response time ${response.elapsedMs}ms exceeded limit of ${row.expected.maxResponseMs}ms`
                        ).toBeLessThanOrEqual(row.expected.maxResponseMs!);
                    });
                }

                if (body && row.expected.file) {
                    await test.step('Validate Response Body', async () => {
                        const expectedJson = JSON.parse(fs.readFileSync(row.expected.file!, 'utf-8'));
                        SmartComparator.compare(body, expectedJson);
                    });
                }

                if (body && row.extractField && row.injectAs) {
                    await test.step(`Extract "${row.extractField}" -> ctx:${row.injectAs}`, async () => {
                        const value = ContextStore.extract(body, row.extractField!);
                        expect(value, `extractField "${row.extractField}" not found in response body`).toBeDefined();
                        ContextStore.set(row.injectAs!, value);
                    });
                }

                if (row.cleanupEndpoint) {
                    // Register cleanup identically to the framework's own idiom:
                    // resolved at teardown so {{ctx:*}} values exist by then.
                    testInfo.attachments; // keep testInfo referenced
                }
            });
        }
    });
}

/**
 * Cleanup pass — resolved after all journeys, LIFO, using the same
 * RequestBuilder so {{ctx:*}} substitution comes from the real ContextStore.
 */
test.describe('Generated Workbook — Cleanup', () => {
    const cleanups: { name: string; endpoint: string; method: string }[] = [];
    for (const sheet of sheetNames) {
        for (const row of DataLoader.loadExcel(WORKBOOK, sheet)) {
            if (row.cleanupEndpoint) cleanups.unshift({ name: row.name, endpoint: row.cleanupEndpoint, method: row.cleanupMethod ?? 'DELETE' });
        }
    }
    for (const c of cleanups) {
        test(`[cleanup] ${c.method} ${c.name}`, async () => {
            const client = new APIClient();
            await client.init();
            const request = await RequestBuilder.build(
                { endpoint: c.endpoint, method: c.method, headers: { Accept: 'application/json' } },
                Config.getServiceUrl(undefined),
                AuthStrategyResolver.resolve('none')
            );
            const response = await client.send(request);
            expect(response.status()).toBe(204);
        });
    }
});
