import { test, expect } from '@playwright/test';
import path from 'path';
import fs from 'fs';

import Users1 from '../../requestPayload/complex/users1.data';
import { Config } from '../../../config/config';
import { APIClient } from '../../client/apiClient';
import { loadExcel } from '../../utils/excelUtils';
import { RequestBuilder } from '../../utils/requestBuilder';
import { SmartComparator } from '../../utils/smartComparator';
import { ContractValidator } from '../../validators/contractValidator';
import { ResponseValidator } from '../../utils/responseValidator';
import { ReportHelper } from '../../utils/reportHelper';
import { ContextStore } from '../../utils/contextStore';
import { AuthStrategyResolver } from '../../auth/AuthStrategyResolver';
import { HealMode } from '../../utils/healMode';

const excelName = 'complex.xlsx';
const sheetName = 'users1';
const users1 = new Users1();
const testData = loadExcel(excelName, sheetName);
test.describe.configure({ mode: 'serial' });

test.describe('Complex Excel Driven API Tests', () => {
    for (const [index, row] of testData.entries()) {
        test(`'@Complex_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint} — ${row.TestName}`, async ({}, testInfo) => {

                //------------------------------------------
                // Smart Run: skip rows parked as open defects
                //------------------------------------------
                const defect = HealMode.openDefect(`${sheetName}::${row.TestName}`);
                if (defect) {
                    testInfo.annotations.push({
                        type: 'Defect',
                        description: `${defect.id} — HTTP ${defect.status} on ${row.Method} ${row.Endpoint}. See the defect report.`
                    });
                }
                test.skip(!!defect, defect
                    ? `Open defect ${defect.id} (HTTP ${defect.status}) — excluded from evidence run`
                    : '');
                const client = new APIClient();
                await client.init();
                //--------------------------------------------
                // Base URL
                //--------------------------------------------
                const baseUrl = Config.getServiceUrl(row.service);
                //--------------------------------------------
                // Authentication
                //--------------------------------------------
                const auth = AuthStrategyResolver.resolve(row.authType);
                //--------------------------------------------
                // Build Payload (undefined for no-body services)
                //--------------------------------------------
                const requestBody = await users1.build(excelName, sheetName, row.TestName, row.PayloadMethod);

                const request = await RequestBuilder.build(
                    {
                        method: row.Method,
                        endpoint: row.Endpoint,
                        expectedStatus: row.ExpectedStatus,
                        headers: {
                            "Content-Type": row.ContentType,
                            "Accept": row.Accept
                        },
                        requestBody,
                        authType: row.authType
                    },
                    baseUrl,
                    auth
                );
                ReportHelper.attachRequest(testInfo, request);
                //--------------------------------------------
                // Execute Request
                //--------------------------------------------
                const response = await client.send(request);
                const status = response.status();
                const body = status === 204 ? null : await response.json();

                ReportHelper.attachResponse(testInfo, status, body);

                //------------------------------------------
                // Smart Run capture (pass 1)
                //------------------------------------------
                // Record the ACTUAL status plus full evidence instead of asserting.
                // The accept / defect decision belongs to frontend/heal.py, not here.
                const expectedStatus = Number(row.expected?.status ?? row.ExpectedStatus);
                const healCapture = HealMode.capturing();
                if (healCapture) {
                    HealMode.record({
                        suite:          'complex/users1',
                        excelName,
                        sheetName,
                        rowIndex:       index,
                        rowName:        row.TestName,
                        method:         row.Method,
                        endpoint:       row.Endpoint,
                        resolvedUrl:    request.url,
                        proxy:          HealMode.isProxyUrl(request.url),
                        expectedStatus,
                        actualStatus:   status,
                        elapsedMs:      response.elapsedMs,
                        requestHeaders: HealMode.redactHeaders(request.headers),
                        requestBody:    request.body,
                        responseBody:   body,
                        environment:    HealMode.environment(),
                        capturedAt:     new Date().toISOString()
                    });
                    testInfo.annotations.push({
                        type: 'Heal',
                        description: `captured: expected ${expectedStatus}, actual ${status}`
                            + (HealMode.isProxyUrl(request.url) ? ' (proxy endpoint)' : '')
                    });
                }

                if (!healCapture) {
                    //--------------------------------------------
                    // Validate Status
                    //--------------------------------------------
                    expect(status, `Expected ${expectedStatus} but got ${status}`).toBe(expectedStatus);
                    //--------------------------------------------
                    // Validate Response Time
                    //--------------------------------------------
                    if (row.expected?.maxResponseMs !== undefined) {
                        expect(response.elapsedMs).toBeLessThanOrEqual(row.expected.maxResponseMs);
                    }
                    //--------------------------------------------
                    // Response Validator
                    //--------------------------------------------
                    await ResponseValidator.validate(response, {
                        status: Number(row.ExpectedStatus),
                        file: row.ExpectedFile
                    });
                    //--------------------------------------------
                    // Smart Comparator
                    //--------------------------------------------
                    if (body && row.ExpectedFile) {
                        const expectedFile = path.join(process.cwd(), row.ExpectedFile);
                        if (fs.existsSync(expectedFile)) {
                            const expected = JSON.parse(fs.readFileSync(expectedFile, 'utf8'));
                            SmartComparator.compare(body, expected);
                        }
                    }
                    //--------------------------------------------
                    // Contract Validation
                    //--------------------------------------------
                    if (body && row.ContractFile) {
                        try {
                            await ContractValidator.validate(row.ContractFile, row.Endpoint, row.Method, status, body);
                        } catch (err: any) {
                            if (err.message?.startsWith('No schema found')) {
                                testInfo.annotations.push({
                                    type: 'Schema',
                                    description: `No schema found for ${row.Method} ${row.Endpoint}`
                                });
                            } else {
                                throw err;
                            }
                        }
                    }
                }
                //--------------------------------------------
                // Extract Context
                //--------------------------------------------
                if (body && row.extractField && row.injectAs) {
                    const value = ContextStore.extract(body, row.extractField);
                    if (value !== undefined && value !== null) ContextStore.set(row.injectAs, value);
                }
                //--------------------------------------------
                // Cleanup
                //--------------------------------------------
                if (row.cleanupEndpoint) {
                    const cleanupRequest = await RequestBuilder.build(
                        {
                            endpoint: row.cleanupEndpoint,
                            method: row.cleanupMethod ?? 'DELETE',
                            headers: row.headers,
                            requestBody: undefined
                        },
                        baseUrl,
                        auth
                    );
                    await client.send(cleanupRequest);
                }
                if (!healCapture) {
                    //--------------------------------------------
                    // Governed negative-matrix assertions
                    //--------------------------------------------
                    if (['invalidJson', 'emptyPayload', 'missingMandatory', 'missingField', 'invalidField'].includes(row.PayloadMethod)) {
                        expect(status).toBe(Number(row.ExpectedStatus));
                    }

                    const acceptHeader = row.headers?.Accept ?? row.headers?.accept ?? row.Accept;
                    const invalidAcceptHeaders = ['application/xml', 'text/html', 'text/plain', 'image/png', 'application/pdf'];
                    if (acceptHeader && invalidAcceptHeaders.includes(acceptHeader)) {
                        expect(status).toBe(Number(row.ExpectedStatus));
                    }

                    if (['OPTIONS', 'HEAD', 'TRACE'].includes(row.Method.toUpperCase())) {
                        expect(status).toBe(Number(row.ExpectedStatus));
                    }

                    if (row.Endpoint.includes('invalid') || row.Endpoint.includes('notfound') || row.Endpoint.includes('404')) {
                        expect(status).toBe(404);
                    }
                }
            });
    }
});
