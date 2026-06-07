import { expect } from '@playwright/test';

export class ResponseValidator {

    static async validate(response: any, expected: any) {

        expect(response.status()).toBe(expected.status);

        const body = await response.json();

        if (expected.body) {
            for (const key in expected.body) {
                const actual = this.getValue(body, key);
                expect(actual).toBe(expected.body[key]);
            }
        }

        return body;
    }

    static getValue(obj: any, path: string) {
        return path.split('.').reduce((o, k) => o?.[k], obj);
    }
}