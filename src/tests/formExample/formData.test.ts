import { test, expect } from "@playwright/test";
import path from "path";
import fs from "fs";

import FormDataPayload from "../../requestPayload/formExample/formData.data";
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
import { startUploadMock, UploadMock } from "../../../mocks/uploadContractServer";

const excelName = "formExample.xlsx";
const sheetName = "formData1";

const payloadBuilder = new FormDataPayload();
const testData = loadExcel(excelName, sheetName);

test.describe.configure({ mode: "serial" });

// Run the suite against the spec-compliant upload mock so the standards-correct
// expected statuses (405/406/415/…) are validated deterministically, offline.
let uploadMock: UploadMock;
test.beforeAll(async () => {
    uploadMock = await startUploadMock();
    process.env.BASE_URL = uploadMock.url;
});
test.afterAll(async () => {
    delete process.env.BASE_URL;
    await uploadMock?.stop();
});

test.describe("FormData API Tests", () => {
    for (const [index, row] of testData.entries()) {

        test(
            `'@FormData_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint} — ${row.TestName}`,
            async ({}, testInfo) => {

                const client = new APIClient();
                await client.init();

                //------------------------------------------
                // Base URL
                //------------------------------------------
                const baseUrl = Config.getServiceUrl(row.ServiceName ?? row.service);

                //------------------------------------------
                // Authentication
                //------------------------------------------
                const auth = AuthStrategyResolver.resolve(
                    row.AuthType ?? row.Authentication ?? row.authType
                );

                //------------------------------------------
                // Build Payload
                //------------------------------------------
                const requestBody = await payloadBuilder.build(
                    excelName,
                    sheetName,
                    row.TestName,
                    row.PayloadMethod
                );

                //------------------------------------------
                // Build Request
                //------------------------------------------
                const request = await RequestBuilder.build(
                    {
                        method: row.Method,
                        endpoint: row.Endpoint,
                        headers: {
                            "Content-Type": row.ContentType,
                            Accept: row.Accept
                        },
                        payloadType: "FORMDATA",
                        requestBody,
                        authType: row.Authentication ?? row.authType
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
                // Status Validation
                //------------------------------------------
                expect(status).toBe(
                    Number(row.ExpectedStatus)
                );

                //------------------------------------------
                // Response Time
                //------------------------------------------
                if (
                    row.MaxResponseMs &&
                    Number(row.MaxResponseMs) > 0
                ) {
                    expect(response.elapsedMs).toBeLessThanOrEqual(
                        Number(row.MaxResponseMs)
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
                // Expected JSON Compare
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
                if (
                    body &&
                    row.ContractFile
                ) {
                    await ContractValidator.validate(
                        row.ContractFile,
                        row.Endpoint,
                        row.Method,
                        status,
                        body
                    );
                }

                //------------------------------------------
                // Context Extraction
                //------------------------------------------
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
                                    "DELETE",
                                headers: {},
                                requestBody: undefined
                            },
                            baseUrl,
                            auth
                        );

                    await client.send(cleanupRequest);
                }

                //------------------------------------------
                // Extra Assertions
                //------------------------------------------

                // Invalid Endpoint
                if (
                    row.TestName ===
                    "Invalid Endpoint"
                ) {
                    expect(status).toBe(404);
                }

                // Unsupported Methods
                if (
                    [
                        "Unsupported GET",
                        "Unsupported PUT",
                        "Unsupported PATCH",
                        "Unsupported DELETE",
                        "Unsupported OPTIONS",
                        "Unsupported HEAD"
                    ].includes(row.TestName)
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Invalid Accept Headers
                if (
                    [
                        "Invalid Header XML",
                        "Invalid Header HTML",
                        "Invalid Header TEXT",
                        "Invalid Header PNG",
                        "Invalid Header PDF"
                    ].includes(row.TestName)
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Invalid Content Type
                if (
                    row.TestName ===
                    "Invalid Content Type"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Missing File
                if (
                    row.TestName ===
                    "Missing Required File"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Invalid File Path
                if (
                    row.TestName ===
                    "Invalid File Path"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Empty Form
                if (
                    row.TestName ===
                    "Empty FormData"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Missing API Key
                if (
                    row.TestName ===
                    "Missing API Key"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Invalid API Key
                if (
                    row.TestName ===
                    "Invalid API Key"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                // Missing Authorization
                if (
                    row.TestName ===
                    "Missing Authorization"
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

            }
        );

    }
});