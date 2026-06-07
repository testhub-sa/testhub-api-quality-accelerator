import { TestInfo } from '@playwright/test';

export class ReportHelper {

    static attachRequest(testInfo: TestInfo, request: any) {
        const body = request.body
            ? JSON.stringify(request.body, null, 2)
            : '(no body)';

        testInfo.annotations.push({
            type: 'Request',
            description: `${request.method.toUpperCase()} ${request.url}\n\n${body}`
        });
    }

    static attachResponse(testInfo: TestInfo, status: number, body: any) {
        const bodyStr = body !== null && body !== undefined && body !== ''
            ? JSON.stringify(body, null, 2)
            : '(no body)';

        testInfo.annotations.push({
            type: 'Response',
            description: `Status: ${status}\n\n${bodyStr}`
        });
    }
}
