import { test, expect } from '@playwright/test';
import path from 'path';
import fs from 'fs';

import Users from '../../requestPayload/life/users.data';
import { Config } from '../../../config/config';
import { APIClient } from '../../client/apiClient';
//import { DataLoader } from '../../utils/dataLoader';
import { loadExcel } from '../../utils/excelUtils';
import { RequestBuilder } from '../../utils/requestBuilder';
import { SmartComparator } from '../../utils/smartComparator';
import { ContractValidator } from '../../validators/contractValidator';
import { ResponseValidator } from '../../utils/responseValidator';
import { ReportHelper } from '../../utils/reportHelper';
import { ContextStore } from '../../utils/contextStore';
import { AuthStrategyResolver } from '../../auth/AuthStrategyResolver';

const excelName = 'life.xlsx';
const sheetName = 'users';
const users = new Users();
const testData = loadExcel(excelName, sheetName);
test.describe.configure({ mode: 'serial' });

test.describe('Life Excel Driven API Tests', () => {
    for (const [index, row] of testData.entries()) {
        test(`'@Life_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint}`, async ({}, testInfo) => {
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
                // Build Payload
                //--------------------------------------------
                const requestBody = await users.build(excelName, sheetName, row.TestName, row.PayloadMethod);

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

                ReportHelper.attachResponse(
                    testInfo,
                    status,
                    body
                );
                //--------------------------------------------
                // Validate Status
                //--------------------------------------------
                const expectedStatus = Number(
                    row.expected?.status ??
                    row.ExpectedStatus
                );

                expect(
                    status,
                    `Expected ${expectedStatus} but got ${status}`
                ).toBe(expectedStatus);
                //--------------------------------------------
                // Validate Response Time
                //--------------------------------------------
                if (row.expected?.maxResponseMs !== undefined) {
                    expect(response.elapsedMs)
                        .toBeLessThanOrEqual(row.expected.maxResponseMs);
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
                        const expected = JSON.parse(
                            fs.readFileSync(
                                expectedFile,
                                'utf8'
                            )
                        );
                        SmartComparator.compare(body, expected);
                    }
                }
                //--------------------------------------------
                // Contract Validation
                //--------------------------------------------
                if (body && row.ContractFile) {
                    try {
                        await ContractValidator.validate(
                            row.ContractFile,
                            row.Endpoint,
                            row.Method,
                            status,
                            body
                        );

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
                //--------------------------------------------
                // Extract Context
                //--------------------------------------------
                if (body && row.extractField && row.injectAs) {
                    const value = ContextStore.extract(body, row.extractField);
                    if (value !== undefined && value !== null) {
                        ContextStore.set(row.injectAs, value);
                    }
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

                //--------------------------------------------
                // Invalid JSON
                //--------------------------------------------
                if (row.PayloadMethod === 'invalidJson') {
                    expect(status).toBe(Number(row.ExpectedStatus));
                }

                //--------------------------------------------
                // Empty Payload
                //--------------------------------------------
                if (row.PayloadMethod === 'emptyPayload') {
                    expect(status).toBe(Number(row.ExpectedStatus));
                }

                //--------------------------------------------
                // Missing Mandatory Fields
                //--------------------------------------------
                if (row.PayloadMethod === 'missingMandatory') {
                    expect(status).toBe(Number(row.ExpectedStatus));
                }

                //--------------------------------------------
                // Invalid Field Values
                //--------------------------------------------
                if (row.PayloadMethod === 'invalidField') {
                    expect(status).toBe(Number(row.ExpectedStatus));
                }

                //--------------------------------------------
                // Unsupported Headers
                //--------------------------------------------
                const acceptHeader = row.headers?.Accept ?? row.headers?.accept;
                const invalidAcceptHeaders = [
                    'application/xml',
                    'text/html',
                    'text/plain',
                    'image/png',
                    'application/pdf'
                ];

                if (acceptHeader && invalidAcceptHeaders.includes(acceptHeader)) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                //--------------------------------------------
                // Unsupported HTTP Methods
                //--------------------------------------------
                if (['OPTIONS', 'HEAD', 'TRACE'].includes(row.Method.toUpperCase())) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                //--------------------------------------------
                // Invalid Endpoint
                //--------------------------------------------
                if (
                    row.Endpoint.includes('invalid') ||
                    row.Endpoint.includes('notfound') ||
                    row.Endpoint.includes('404')
                ) {
                    expect(status).toBe(404);
                }
            });
    }
});