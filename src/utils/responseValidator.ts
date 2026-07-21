// import { expect } from '@playwright/test';

// export class ResponseValidator {

//     static async validate(response: any, expected: any) {

//         expect(response.status()).toBe(expected.status);

//         const body = await response.json();

//         if (expected.body) {
//             for (const key in expected.body) {
//                 const actual = this.getValue(body, key);
//                 expect(actual).toBe(expected.body[key]);
//             }
//         }

//         return body;
//     }

//     static getValue(obj: any, path: string) {
//         return path.split('.').reduce((o, k) => o?.[k], obj);
//     }
// }

import { expect } from "@playwright/test";
import fs from "fs";
import path from "path";

export class ResponseValidator {

    static async validate(response: any, expected: any) {

        //----------------------------------------
        // Status
        //----------------------------------------

        if (expected?.status !== undefined) {

            expect(
                response.status(),
                `Expected status ${expected.status} but got ${response.status()}`
            ).toBe(Number(expected.status));

        }

        //----------------------------------------
        // Response Body
        //----------------------------------------

        const body = await response.json();

        //----------------------------------------
        // Expected Body Object
        //----------------------------------------

        if (expected?.body) {

            for (const key in expected.body) {

                const actual = this.getValue(body, key);

                expect(
                    actual,
                    `Mismatch for field "${key}"`
                ).toEqual(expected.body[key]);

            }

        }

        //----------------------------------------
        // Expected File
        //----------------------------------------

        if (expected?.file) {

            const filePath = path.join(
                process.cwd(),
                expected.file
            );

            if (fs.existsSync(filePath)) {

                const expectedBody = JSON.parse(
                    fs.readFileSync(filePath, "utf8")
                );

                expect(body).toMatchObject(expectedBody);

            } else {

                console.warn(
                    `Expected response file not found: ${filePath}`
                );

            }

        }

        return body;
    }

    static getValue(obj: any, property: string) {

        return property
            .split(".")
            .reduce((o, k) => o?.[k], obj);

    }

}