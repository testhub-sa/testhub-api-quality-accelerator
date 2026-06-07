import fs from 'fs';
import yaml from 'js-yaml';
import xlsx from 'xlsx';

interface ExcelRow {
    name: string;
    endpoint: string;
    method: string;
    expectedStatus: number;
    requestBody?: string;  // JSON string — parsed to object when present
    expectedFile?: string; // path to JSON file for SmartComparator
    authType?: string;     // apikey | basic | oauth2 | none | (empty = RequestBuilder defaults)
    headers?: string;      // JSON string of custom headers e.g. {"Accept":"application/json"}
}

interface MockExcelRow {
    name: string;
    endpoint: string;
    method: string;
    requestBody?: string;
    authType?: string;
    headers?: string;
    mockStatus: number;
    mockBody?: string;
    mockHeaders?: string;
    mockDelayMs?: number;
    flakyCallsToFail?: number;
    expectedStatus: number;
    expectedFile?: string;
    expectedHeaders?: string;    // JSON — response headers to assert
    expectedCallCount?: number;  // assert how many times the mock was hit
    expectedMinDurationMs?: number; // assert minimum response time
}

export class DataLoader {

    static loadYAML(path: string) {

        return yaml.load(
            fs.readFileSync(path, 'utf-8')
        );

    }

    static loadExcel(
        filePath: string,
        sheetName: string
    ) {

        const workbook =
            xlsx.readFile(filePath);

        const worksheet =
            workbook.Sheets[sheetName];

        const rows =
            xlsx.utils.sheet_to_json<ExcelRow>(
                worksheet
            );

        return rows.map(row => ({
            name:        row.name,
            endpoint:    row.endpoint,
            method:      row.method,
            authType:    row.authType  || undefined,
            headers:     row.headers   ? JSON.parse(String(row.headers))     : undefined,
            requestBody: row.requestBody ? JSON.parse(String(row.requestBody)) : undefined,
            expected: {
                status: Number(row.expectedStatus),
                ...(row.expectedFile ? { file: row.expectedFile } : {})
            }
        }));

    }

    static loadMockExcel(filePath: string, sheetName: string) {
        const workbook = xlsx.readFile(filePath);
        const worksheet = workbook.Sheets[sheetName];
        const rows = xlsx.utils.sheet_to_json<MockExcelRow>(worksheet);

        // Treat undefined, null and empty string all as "not provided"
        const has = (v: any) => v !== undefined && v !== null && String(v).trim() !== '';

        return rows.map(row => ({
            name:        row.name,
            endpoint:    row.endpoint,
            method:      row.method,
            authType:    has(row.authType)    ? row.authType    : undefined,
            headers:     has(row.headers)     ? JSON.parse(String(row.headers))    : undefined,
            requestBody: has(row.requestBody) ? JSON.parse(String(row.requestBody)): undefined,
            mock: {
                status:           Number(row.mockStatus ?? 200),
                body:             has(row.mockBody)    ? JSON.parse(String(row.mockBody))    : undefined,
                headers:          has(row.mockHeaders) ? JSON.parse(String(row.mockHeaders)) : undefined,
                delayMs:          has(row.mockDelayMs) ? Number(row.mockDelayMs)  : undefined,
                flakyCallsToFail: Number(row.flakyCallsToFail ?? 0)
            },
            expected: {
                status:        Number(row.expectedStatus),
                file:          has(row.expectedFile)          ? row.expectedFile          : undefined,
                headers:       has(row.expectedHeaders)       ? JSON.parse(String(row.expectedHeaders)) : undefined,
                callCount:     has(row.expectedCallCount)     ? Number(row.expectedCallCount)     : undefined,
                minDurationMs: has(row.expectedMinDurationMs) ? Number(row.expectedMinDurationMs) : undefined
            }
        }));
    }

}