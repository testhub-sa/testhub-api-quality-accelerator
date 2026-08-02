import { readTestDataFromExcel } from '../../utils/excelUtils';

type ExcelTestData = Record<string, any>;

export default class UrlEncodedPayload {

    private async getData(
        excelName: string,
        sheetName: string,
        testName: string
    ): Promise<ExcelTestData> {
        return await readTestDataFromExcel(
            excelName,
            sheetName,
            testName
        );
    }

    //---------------------------------------
    // Happy Path
    //---------------------------------------

    async create(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        const data = await this.getData(
            excelName,
            sheetName,
            testName
        );

        return {
            name: data.name,
            job: data.job
        };
    }

    //---------------------------------------
    // Empty Payload
    //---------------------------------------

    async emptyPayload() {
        return {};
    }

    //---------------------------------------
    // Missing Name
    //---------------------------------------

    async missingName(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        const data = await this.getData(
            excelName,
            sheetName,
            testName
        );

        return {
            job: data.job
        };
    }

    //---------------------------------------
    // Missing Job
    //---------------------------------------

    async missingJob(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        const data = await this.getData(
            excelName,
            sheetName,
            testName
        );

        return {
            name: data.name
        };
    }

    //---------------------------------------
    // Invalid Name
    //---------------------------------------

    async invalidName(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        const data = await this.getData(
            excelName,
            sheetName,
            testName
        );

        return {
            name: "@@@###$$$",
            job: data.job
        };
    }

    //---------------------------------------
    // Invalid Job
    //---------------------------------------

    async invalidJob(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        const data = await this.getData(
            excelName,
            sheetName,
            testName
        );

        return {
            name: data.name,
            job: "@@@###$$$"
        };
    }

    //---------------------------------------
    // Long Values
    //---------------------------------------

    async longValues() {

        return {
            name: "A".repeat(500),
            job: "B".repeat(500)
        };
    }

    //---------------------------------------
    // Invalid UrlEncoded
    //---------------------------------------

    async invalidUrlEncoded() {
        return "name=john&&&&&&job";
    }

    //---------------------------------------
    // Dispatcher
    //---------------------------------------

    async build(
        excelName: string,
        sheetName: string,
        testName: string,
        payloadMethod: string
    ) {

        switch (payloadMethod) {

            case "create":
                return await this.create(
                    excelName,
                    sheetName,
                    testName
                );

            case "emptyPayload":
                return await this.emptyPayload();

            case "missingName":
                return await this.missingName(
                    excelName,
                    sheetName,
                    testName
                );

            case "missingJob":
                return await this.missingJob(
                    excelName,
                    sheetName,
                    testName
                );

            case "invalidName":
                return await this.invalidName(
                    excelName,
                    sheetName,
                    testName
                );

            case "invalidJob":
                return await this.invalidJob(
                    excelName,
                    sheetName,
                    testName
                );

            case "longValues":
                return await this.longValues();

            case "invalidUrlEncoded":
                return await this.invalidUrlEncoded();

            default:
                throw new Error(
                    `Unknown Payload Method: ${payloadMethod}`
                );
        }
    }
}