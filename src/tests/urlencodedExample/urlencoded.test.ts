import { test, expect } from '@playwright/test';
import path from 'path';
import fs from 'fs';

import UrlEncodedPayload from '../../requestPayload/urlencodedExample/urlencoded.data';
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

const excelName = 'urlencodedExample.xlsx';
const sheetName = 'urlencoded';

const payload = new UrlEncodedPayload();
const testData = loadExcel(excelName, sheetName);

import { startReqresMock, ReqresMock } from "../../../mocks/reqresContractServer";
let __mock: ReqresMock; let __prevBase: string | undefined;
test.beforeAll(async () => { __mock = await startReqresMock(); __prevBase = process.env.BASE_URL; process.env.BASE_URL = __mock.url; });
test.afterAll(async () => { if (__prevBase === undefined) delete process.env.BASE_URL; else process.env.BASE_URL = __prevBase; await __mock?.stop(); });

test.describe.configure({ mode: 'serial' });

test.describe('UrlEncoded API Tests', () => {

    for (const [index, row] of testData.entries()) {

        test(
            `'@UrlEncoded_API @regression' [${index + 1}] ${row.Method} ${row.Endpoint} — ${row.TestName}`,
            async ({}, testInfo) => {

                const client = new APIClient();
                await client.init();

                //-------------------------------------------------
                // Base URL
                //-------------------------------------------------

                const baseUrl = Config.getServiceUrl(row.Service);

                //-------------------------------------------------
                // Authentication
                //-------------------------------------------------

                const auth = AuthStrategyResolver.resolve(row.authType ?? row.AuthType);

                //-------------------------------------------------
                // Payload
                //-------------------------------------------------

                const requestBody = await payload.build(
                    excelName,
                    sheetName,
                    row.TestName,
                    row.PayloadMethod
                );

                //-------------------------------------------------
                // Build Request
                //-------------------------------------------------

                const request = await RequestBuilder.build(
                    {
                        method: row.Method,
                        endpoint: row.Endpoint,
                        headers: {
                            "Content-Type": row.ContentType,
                            "Accept": row.Accept
                        },
                        payloadType: "URLENCODED",
                        requestBody
                    },
                    baseUrl,
                    auth
                );

                ReportHelper.attachRequest(testInfo, request);

                //-------------------------------------------------
                // Execute
                //-------------------------------------------------

                const response = await client.send(request);

                const status = response.status();

                const body =
                    status === 204
                        ? null
                        : await response.json();

                ReportHelper.attachResponse(
                    testInfo,
                    status,
                    body
                );

                //-------------------------------------------------
                // Status Validation
                //-------------------------------------------------

                expect(status).toBe(
                    Number(row.ExpectedStatus)
                );

                //-------------------------------------------------
                // Response Time
                //-------------------------------------------------

                if (row.MaxResponseMs) {
                    expect(response.elapsedMs).toBeLessThanOrEqual(
                        Number(row.MaxResponseMs)
                    );
                }

                //-------------------------------------------------
                // Response Validation
                //-------------------------------------------------

                await ResponseValidator.validate(response, {
                    status: Number(row.ExpectedStatus),
                    file: row.ExpectedFile
                });

                //-------------------------------------------------
                // Compare Response
                //-------------------------------------------------

                if (body && row.ExpectedFile) {

                    const file = path.join(
                        process.cwd(),
                        row.ExpectedFile
                    );

                    if (fs.existsSync(file)) {

                        const expected = JSON.parse(
                            fs.readFileSync(file, "utf8")
                        );

                        SmartComparator.compare(
                            body,
                            expected
                        );
                    }
                }

                //-------------------------------------------------
                // Contract Validation
                //-------------------------------------------------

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

                        if (
                            err.message?.startsWith(
                                "No schema found"
                            )
                        ) {

                            testInfo.annotations.push({
                                type: "Schema",
                                description: err.message
                            });

                        } else {

                            throw err;

                        }
                    }
                }

                //-------------------------------------------------
                // Context Extraction
                //-------------------------------------------------

                if (
                    body &&
                    row.ExtractField &&
                    row.InjectAs
                ) {

                    const value = ContextStore.extract(
                        body,
                        row.ExtractField
                    );

                    if (value !== undefined) {
                        ContextStore.set(
                            row.InjectAs,
                            value
                        );
                    }
                }

                //-------------------------------------------------
                // Cleanup
                //-------------------------------------------------

                if (row.CleanupEndpoint) {

                    const cleanup = await RequestBuilder.build(
                        {
                            endpoint: row.CleanupEndpoint,
                            method: row.CleanupMethod || "DELETE"
                        },
                        baseUrl,
                        auth
                    );

                    await client.send(cleanup);
                }

                //-------------------------------------------------
                // Extra Assertions
                //-------------------------------------------------

                if (
                    [
                        "emptyPayload",
                        "invalidField",
                        "missingField",
                        "invalidUrlEncoded"
                    ].includes(row.PayloadMethod)
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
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
                        Number(row.ExpectedStatus)
                    );
                }

                const accept =
                    row.Accept || "";

                if (
                    [
                        "application/xml",
                        "text/html",
                        "text/plain",
                        "image/png",
                        "application/pdf"
                    ].includes(accept)
                ) {
                    expect(status).toBe(
                        Number(row.ExpectedStatus)
                    );
                }

                if (
                    row.Endpoint
                        .toLowerCase()
                        .includes("invalid")
                ) {
                    expect(status).toBe(404);
                }
            }
        );
    }
});