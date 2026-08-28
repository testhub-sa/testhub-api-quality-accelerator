import { test, expect } from "@playwright/test";
import path from "path";
import fs from "fs";

import BinaryPayload from "../../requestPayload/binaryExample/binary.data";
import { Config } from "../../../config/config";
import { APIClient } from "../../client/apiClient";
import { loadExcel } from "../../utils/excelUtils";
import { RequestBuilder } from "../../utils/requestBuilder";
import { SmartComparator } from "../../utils/smartComparator";
import { ContractValidator } from "../../validators/contractValidator";
import { ResponseValidator } from "../../validators/responseValidator";
import { ReportHelper } from "../../utils/reportHelper";
import { ContextStore } from "../../utils/contextStore";
import { AuthStrategyResolver } from "../../auth/AuthStrategyResolver";
import { HealMode } from "../../utils/healMode";

const excelName = "binaryExample.xlsx";
const sheetName = "binary";
const binary = new BinaryPayload();

const testData = loadExcel(excelName, sheetName);

test.describe.configure({ mode: "serial" });

test.describe("Binary Upload API Tests", () => {
    for (const [index, row] of testData.entries()) {

        test(
            `'@Binary_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint} — ${row.TestName}`,
            async ({}, testInfo) => {

                //------------------------------------------
                // Smart Run: skip rows parked as open defects
                //------------------------------------------
                const defect = HealMode.openDefect(`${sheetName}::${row.TestName}`);
                if (defect) {
                    testInfo.annotations.push({
                        type: "Defect",
                        description: `${defect.id} — HTTP ${defect.status} on ${row.Method} ${row.Endpoint}. See the defect report.`
                    });
                }
                test.skip(!!defect, defect
                    ? `Open defect ${defect.id} (HTTP ${defect.status}) — excluded from evidence run`
                    : "");

                //------------------------------------------
                // Client
                //------------------------------------------
                const client = new APIClient();
                await client.init();

                //------------------------------------------
                // Base URL
                //------------------------------------------
                const baseUrl = Config.getServiceUrl(row.service);

                //------------------------------------------
                // Authentication
                //------------------------------------------
                const auth = AuthStrategyResolver.resolve(row.authType);

                //------------------------------------------
                // Payload
                //------------------------------------------
                const payload = await binary.build(
                    excelName,
                    sheetName,
                    row.TestName,
                    row.PayloadMethod
                );

                //------------------------------------------
                // Request
                //------------------------------------------
                const request = await RequestBuilder.build(
                    {
                        method: row.Method,
                        endpoint: row.Endpoint,
                        requestBody: payload,
                        payloadType: "BINARY",
                        headers: {
                            Accept: row.Accept,
                            "Content-Type": row.ContentType
                        }
                    },
                    baseUrl,
                    auth
                );

                ReportHelper.attachRequest(testInfo, request);

                //------------------------------------------
                // Execute
                //------------------------------------------
                const response = await client.send(request);

                const status = response.status();

                let body: any = null;

                try {
                    body = await response.json();
                } catch {
                    body = null;
                }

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
                        suite:          "binaryExample/binary",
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
                        type: "Heal",
                        description: `captured: expected ${expectedStatus}, actual ${status}`
                            + (HealMode.isProxyUrl(request.url) ? " (proxy endpoint)" : "")
                    });
                }


                if (!healCapture) {
                    //------------------------------------------
                    // Status Validation
                    //------------------------------------------
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );

                    //------------------------------------------
                    // Response Time
                    //------------------------------------------
                    if (
                        row.expected &&
                        row.expected.maxResponseMs
                    ) {
                        expect(response.elapsedMs).toBeLessThanOrEqual(
                            Number(row.expected.maxResponseMs)
                        );
                    }

                    //------------------------------------------
                    // Response Validation
                    //------------------------------------------
                    await ResponseValidator.validate(response, {
                        status: Number(row.ExpectedStatus),
                        file: row.ExpectedFile
                    });

                    //------------------------------------------
                    // Smart Compare
                    //------------------------------------------
                    if (
                        body &&
                        row.ExpectedFile &&
                        fs.existsSync(
                            path.resolve(row.ExpectedFile)
                        )
                    ) {
                        const expected = JSON.parse(
                            fs.readFileSync(
                                path.resolve(row.ExpectedFile),
                                "utf8"
                            )
                        );

                        SmartComparator.compare(
                            body,
                            expected
                        );
                    }

                    //------------------------------------------
                    // Contract Validation
                    //------------------------------------------
                    if (body && row.ContractFile) {
                        await ContractValidator.validate(
                            row.ContractFile,
                            row.Endpoint,
                            row.Method,
                            status,
                            body
                        );
                    }
                }

                //------------------------------------------
                // Context Extraction
                //------------------------------------------
                if (
                    body &&
                    row.extractField &&
                    row.injectAs
                ) {
                    const value = ContextStore.extract(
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

                //------------------------------------------
                // Cleanup
                //------------------------------------------
                if (row.cleanupEndpoint) {

                    const cleanupRequest =
                        await RequestBuilder.build(
                            {
                                endpoint:
                                    row.cleanupEndpoint,
                                method:
                                    row.cleanupMethod ??
                                    "DELETE"
                            },
                            baseUrl,
                            auth
                        );

                    await client.send(cleanupRequest);
                }

                if (!healCapture) {
                    //------------------------------------------
                    // Binary Specific Assertions
                    //------------------------------------------

                    // Invalid endpoint
                    if (
                        row.Endpoint
                            .toLowerCase()
                            .includes("invalid")
                    ) {
                        expect(status).toBe(404);
                    }

                    // Unsupported methods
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
                            Number(row.ExpectedStatus)
                        );
                    }

                    // Invalid Accept
                    if (
                        [
                            "application/xml",
                            "text/html",
                            "text/plain",
                            "image/png",
                            "application/pdf"
                        ].includes(row.Accept)
                    ) {
                        expect(status).toBe(
                            Number(row.ExpectedStatus)
                        );
                    }

                    // Invalid Content-Type
                    if (
                        row.ContentType &&
                        row.ContentType.toLowerCase() ===
                            "defect"
                    ) {
                        expect(status).toBe(
                            Number(row.ExpectedStatus)
                        );
                    }
                }
            }
        );
    }
});