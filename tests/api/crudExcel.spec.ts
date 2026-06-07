import { test, expect } from '@playwright/test';
import fs from 'fs';

import { APIClient } from '../../src/client/apiClient';
import { DataLoader } from '../../src/utils/dataLoader';
import { RequestBuilder } from '../../src/utils/requestBuilder';
import { SmartComparator } from '../../src/utils/smartComparator';
import { AuthStrategyResolver } from '../../src/auth/AuthStrategyResolver';
import { ReportHelper } from '../../src/utils/reportHelper';
import { Config } from '../../config/config';

const testData = DataLoader.loadExcel('test-data/excel/crud-tests.xlsx', 'CRUD');

test.describe('CRUD API Tests - Excel Driven', () => {

    for (const row of testData) {

        test(`[${row.method}] ${row.name}`, async ({}, testInfo) => {

            const client = new APIClient();
            await client.init();
            const env = Config.getEnv();
            const auth = AuthStrategyResolver.resolve(row.authType);

            // ── STEP 1: Build Request ──────────────────────────────────────
            const request = await test.step('Build Request', async () => {
                return await RequestBuilder.build(row, env.baseUrl, auth);
            });

            ReportHelper.attachRequest(testInfo, request);

            // ── STEP 2: Send Request ───────────────────────────────────────
            const response = await test.step('Send Request', async () => {
                return await client.send(request);
            });

            const status = response.status();
            const body = status !== 204 ? await response.json() : null;

            ReportHelper.attachResponse(testInfo, status, body);

            // ── STEP 3: Validate Status ────────────────────────────────────
            await test.step('Validate Status', async () => {
                expect(status, `Expected ${row.expected.status}, got ${status} for ${row.method} ${row.endpoint}`)
                    .toBe(row.expected.status);
            });

            // ── STEP 4: Validate Response Body ─────────────────────────────
            if (body && row.expected.file) {
                await test.step('Validate Response Body', async () => {
                    const expectedJson = JSON.parse(fs.readFileSync(row.expected.file!, 'utf-8'));
                    SmartComparator.compare(body, expectedJson);
                });
            }
        });
    }
});
