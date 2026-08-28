// src/tests/complex/usersXml.test.ts

import { test, expect } from "@playwright/test";
import path from "path";
import fs from "fs";

import UsersXml from '../../requestPayload/complex/usersXml.data';
import { Config } from '../../../config/config';
import { APIClient } from '../../client/apiClient';
import { loadExcel } from '../../utils/excelUtils';
import { RequestBuilder } from '../../utils/requestBuilder';
import { SmartComparator } from '../../utils/smartComparator';
import { ContractValidator } from '../../validators/contractValidator';
import { ResponseValidator } from '../../validators/responseValidator';
import { ReportHelper } from '../../utils/reportHelper';
import { ContextStore } from '../../utils/contextStore';
import { AuthStrategyResolver } from '../../auth/AuthStrategyResolver';
import { HealMode } from '../../utils/healMode';

const excelName = 'complex.xlsx';
const sheetName = 'usersXml';

const usersXml = new UsersXml();
const testData = loadExcel(excelName, sheetName);

test.describe.configure({
    mode: "serial"
});

test.describe("XML Excel Driven API Tests", () => {

    for (const [index, row] of testData.entries()) {

        test(
            `'@XML_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint} — ${row.TestName}`,
            async ({}, testInfo) => {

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

                //--------------------------------------------
                // Client
                //--------------------------------------------

                const client = new APIClient();

                await client.init();

                //--------------------------------------------
                // Base URL
                //--------------------------------------------

                const baseUrl =
                    Config.getServiceUrl(row.service);

                //--------------------------------------------
                // Authentication
                //--------------------------------------------

                const auth =
                    AuthStrategyResolver.resolve(
                        row.authType
                    );

                //--------------------------------------------
                // Payload
                //--------------------------------------------

                const requestBody =
                    await usersXml.build(
                        excelName,
                        sheetName,
                        row.TestName,
                        row.PayloadMethod
                    );

                //--------------------------------------------
                // Request
                //--------------------------------------------

                const request =
                    await RequestBuilder.build(
                        {
                            method: row.Method,
                            endpoint: row.Endpoint,

                            headers: {
                                "Content-Type": row.ContentType,
                                Accept: row.Accept
                            },

                            payloadType: "XML",

                            requestBody,

                            authType: row.authType
                        },

                        baseUrl,
                        auth
                    );

                ReportHelper.attachRequest(
                    testInfo,
                    request
                );

                //--------------------------------------------
                // Execute
                //--------------------------------------------

                const response =
                    await client.send(request);

                const status =
                    response.status();

                const body =
                    status === 204
                        ? null
                        : await response.json();

                ReportHelper.attachResponse(
                    testInfo,
                    status,
                    body
                );

                //------------------------------------------
                // Smart Run capture (pass 1)
                //------------------------------------------
                // Record the ACTUAL status plus full evidence instead of asserting.
                // The accept / defect decision belongs to frontend/heal.py, not here.
                const expectedStatus = Number(row.expected?.status ?? row.ExpectedStatus);
                const healCapture = HealMode.capturing();
                if (healCapture) {
                    HealMode.record({
                        suite:          'complex/usersXml',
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
                    // Status Validation
                    //--------------------------------------------

                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );

                    //--------------------------------------------
                    // Response Time
                    //--------------------------------------------

                    if (
                        row.expected?.maxResponseMs !==
                        undefined
                    ) {
                        expect(
                            response.elapsedMs
                        ).toBeLessThanOrEqual(
                            row.expected.maxResponseMs
                        );
                    }

                    //--------------------------------------------
                    // Response Validation
                    //--------------------------------------------

                    await ResponseValidator.validate(
                        response,
                        {
                            status:
                                Number(
                                    row.ExpectedStatus
                                ),
                            file:
                                row.ExpectedFile
                        }
                    );

                    //--------------------------------------------
                    // Smart Compare
                    //--------------------------------------------

                    if (
                        body &&
                        row.ExpectedFile
                    ) {

                        const expectedFile =
                            path.join(
                                process.cwd(),
                                row.ExpectedFile
                            );

                        if (
                            fs.existsSync(
                                expectedFile
                            )
                        ) {

                            const expected =
                                JSON.parse(
                                    fs.readFileSync(
                                        expectedFile,
                                        "utf8"
                                    )
                                );

                            SmartComparator.compare(
                                body,
                                expected
                            );

                        }

                    }

                    //--------------------------------------------
                    // Contract Validation
                    //--------------------------------------------

                    if (
                        body &&
                        row.ContractFile
                    ) {

                        try {

                            await ContractValidator.validate(
                                row.ContractFile,
                                row.Endpoint,
                                row.Method,
                                status,
                                body
                            );

                        } catch (err: any) {

                            if (
                                err.message?.startsWith(
                                    "No schema found"
                                )
                            ) {

                                testInfo.annotations.push({
                                    type: "Schema",
                                    description:
                                        `No schema found for ${row.Method} ${row.Endpoint}`
                                });

                            } else {

                                throw err;

                            }

                        }

                    }
                }

                //--------------------------------------------
                // Context Extraction
                //--------------------------------------------

                if (
                    body &&
                    row.extractField &&
                    row.injectAs
                ) {

                    const value =
                        ContextStore.extract(
                            body,
                            row.extractField
                        );

                    if (
                        value !== undefined &&
                        value !== null
                    ) {

                        ContextStore.set(
                            row.injectAs,
                            value
                        );

                    }

                }

                //--------------------------------------------
                // Cleanup
                //--------------------------------------------

                if (
                    row.cleanupEndpoint
                ) {

                    const cleanupRequest =
                        await RequestBuilder.build(
                            {
                                endpoint:
                                    row.cleanupEndpoint,

                                method:
                                    row.cleanupMethod ??
                                    "DELETE",

                                requestBody:
                                    undefined
                            },

                            baseUrl,
                            auth
                        );

                    await client.send(
                        cleanupRequest
                    );

                }

                if (!healCapture) {
                    //--------------------------------------------
                    // XML Specific Assertions
                    //--------------------------------------------

                    if (
                        row.PayloadMethod ===
                        "invalidXml"
                    ) {

                        expect(status).toBe(
                            Number(
                                row.ExpectedStatus
                            )
                        );

                    }

                    if (
                        [
                            "GET",
                            "PUT",
                            "PATCH",
                            "DELETE",
                            "OPTIONS",
                            "HEAD"
                        ].includes(
                            row.Method.toUpperCase()
                        )
                    ) {

                        expect(status).toBe(
                            Number(
                                row.ExpectedStatus
                            )
                        );

                    }

                    if (
                        row.Endpoint.includes(
                            "invalid"
                        )
                    ) {

                        expect(status).toBe(404);

                    }
                }

            }
        );

    }

});