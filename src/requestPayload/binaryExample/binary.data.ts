import * as path from "path";
import { readTestDataFromExcel } from "../../utils/excelUtils";

type ExcelTestData = Record<string, any>;

export default class BinaryPayload {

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

    //------------------------------------------
    // Happy Path
    //------------------------------------------

    async uploadBinary(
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
            payloadType: "BINARY",
            body: path.resolve(data.FilePath)
        };
    }

    //------------------------------------------
    // Empty Binary
    //------------------------------------------

    async emptyBinary() {
        return {
            payloadType: "BINARY",
            body: ""
        };
    }

    //------------------------------------------
    // Invalid Path
    //------------------------------------------

    async invalidPath() {
        return {
            payloadType: "BINARY",
            body: "C:/invalid/path/file.pdf"
        };
    }

    //------------------------------------------
    // Missing File
    //------------------------------------------

    async missingFile() {
        return {
            payloadType: "BINARY",
            body: undefined
        };
    }

    //------------------------------------------
    // Large File
    //------------------------------------------

    async largeFile(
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
            payloadType: "BINARY",
            body: path.resolve(data.LargeFilePath)
        };
    }

    //------------------------------------------
    // Empty File
    //------------------------------------------

    async emptyFile(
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
            payloadType: "BINARY",
            body: path.resolve(data.EmptyFilePath)
        };
    }

    //------------------------------------------
    // Readonly File
    //------------------------------------------

    async readOnlyFile(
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
            payloadType: "BINARY",
            body: path.resolve(data.ReadOnlyFilePath)
        };
    }

    //------------------------------------------
    // Unsupported Extension
    //------------------------------------------

    async unsupportedExtension(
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
            payloadType: "BINARY",
            body: path.resolve(data.InvalidExtensionPath)
        };
    }

    //------------------------------------------
    // Dispatcher
    //------------------------------------------

    async build(
        excelName: string,
        sheetName: string,
        testName: string,
        payloadMethod: string
    ) {

        switch (payloadMethod) {

            case "uploadBinary":
                return await this.uploadBinary(
                    excelName,
                    sheetName,
                    testName
                );

            case "emptyBinary":
                return await this.emptyBinary();

            case "invalidPath":
                return await this.invalidPath();

            case "missingFile":
                return await this.missingFile();

            case "largeFile":
                return await this.largeFile(
                    excelName,
                    sheetName,
                    testName
                );

            case "emptyFile":
                return await this.emptyFile(
                    excelName,
                    sheetName,
                    testName
                );

            case "readOnlyFile":
                return await this.readOnlyFile(
                    excelName,
                    sheetName,
                    testName
                );

            case "unsupportedExtension":
                return await this.unsupportedExtension(
                    excelName,
                    sheetName,
                    testName
                );

            default:
                throw new Error(
                    `Unknown Payload Method: ${payloadMethod}`
                );
        }
    }

}