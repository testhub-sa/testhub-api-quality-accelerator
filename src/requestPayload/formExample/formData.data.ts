import { readTestDataFromExcel } from "../../utils/excelUtils";
import fs from "fs";

type ExcelTestData = Record<string, any>;

export default class FormDataPayload {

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

    //--------------------------------------------------------
    // Happy Path
    //--------------------------------------------------------
    async uploadFile(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: data.DropdownKey1,
                    value: data.Value1,
                    description: data.Description1 || ""
                },
                {
                    key: data.Key2,
                    type: data.DropdownKey2,
                    value: data.Value2,
                    description: data.Description2 || ""
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Text Only
    //--------------------------------------------------------
    async textOnly(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key2,
                    type: "Text",
                    value: data.Value2
                }
            ]
        };
    }

    //--------------------------------------------------------
    // File Only
    //--------------------------------------------------------
    async fileOnly(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: data.Value1
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Empty Body
    //--------------------------------------------------------
    async emptyForm() {

        return {
            payloadType: "FORMDATA",
            fields: []
        };
    }

    //--------------------------------------------------------
    // Missing File
    //--------------------------------------------------------
    async missingFile(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key2,
                    type: "Text",
                    value: data.Value2
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Missing Text
    //--------------------------------------------------------
    async missingText(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: data.Value1
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Invalid File Path
    //--------------------------------------------------------
    async invalidFilePath(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: "test-data/files/does-not-exist.pdf"
                },
                {
                    key: data.Key2,
                    type: "Text",
                    value: data.Value2
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Invalid Extension
    //--------------------------------------------------------
    async invalidExtension(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: "test-data/files/virus.exe"
                },
                {
                    key: data.Key2,
                    type: "Text",
                    value: data.Value2
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Large File
    //--------------------------------------------------------
    async largeFile(
        excelName: string,
        sheetName: string,
        testName: string
    ) {

        return await this.uploadFile(
            excelName,
            sheetName,
            testName
        );
    }

    //--------------------------------------------------------
    // Empty File
    //--------------------------------------------------------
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: "test-data/files/empty.txt"
                },
                {
                    key: data.Key2,
                    type: "Text",
                    value: data.Value2
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Duplicate Upload
    //--------------------------------------------------------
    // "Duplicate" is a stateful server condition; a single stateless request
    // can't express it, so the contract mock honours a `simulateDuplicate`
    // marker field and responds 409.
    async duplicateUpload(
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
            payloadType: "FORMDATA",

            fields: [
                {
                    key: data.Key1,
                    type: "File",
                    value: data.Value1
                },
                {
                    key: "simulateDuplicate",
                    type: "Text",
                    value: "true"
                }
            ]
        };
    }

    //--------------------------------------------------------
    // Convert framework payload to RequestBuilder format
    //--------------------------------------------------------
    async build(
        excelName: string,
        sheetName: string,
        testName: string,
        payloadMethod: string
    ) {

        let payload: any;

        switch (payloadMethod) {

            // Sheet-driven scenario names that share the standard single/two-field
            // upload shape. Behaviour is identical to uploadFile — the scenario's
            // intent lives in the row's headers/auth/expected-status, not a new
            // payload shape.
            case "uploadFile":
            case "uploadTxt":
            case "uploadPng":
            case "uploadZip":
            case "multipleFiles":
            case "invalidApiKey":
            case "invalidEmail":
            case "uploadSpaces":
            case "uploadUnicode":
                payload = await this.uploadFile(excelName, sheetName, testName);
                break;

            case "emptyFormData":
                payload = await this.emptyForm();
                break;

            case "duplicateUpload":
                payload = await this.duplicateUpload(excelName, sheetName, testName);
                break;

            case "textOnly":
                payload = await this.textOnly(excelName, sheetName, testName);
                break;

            case "fileOnly":
                payload = await this.fileOnly(excelName, sheetName, testName);
                break;

            case "emptyForm":
                payload = await this.emptyForm();
                break;

            case "missingFile":
                payload = await this.missingFile(excelName, sheetName, testName);
                break;

            case "missingText":
                payload = await this.missingText(excelName, sheetName, testName);
                break;

            case "invalidFilePath":
                payload = await this.invalidFilePath(excelName, sheetName, testName);
                break;

            case "invalidExtension":
                payload = await this.invalidExtension(excelName, sheetName, testName);
                break;

            case "largeFile":
                payload = await this.largeFile(excelName, sheetName, testName);
                break;

            case "emptyFile":
                payload = await this.emptyFile(excelName, sheetName, testName);
                break;

            default:
                throw new Error(`Unknown Payload Method: ${payloadMethod}`);
        }

        const body: Record<string, any> = {};
        const files: any[] = [];

        for (const field of payload.fields ?? []) {

            if (field.type === "File") {

                if (fs.existsSync(field.value)) {

                    files.push({
                        field: field.key,
                        path: field.value,
                        filename: field.value.split(/[\\/]/).pop()
                    });

                } else {

                    files.push({
                        field: field.key,
                        path: field.value,
                        filename: field.value.split(/[\\/]/).pop()
                    });

                }

            } else {

                body[field.key] = field.value;

            }
        }

        return {
            payloadType: "FORMDATA",
            body,
            files
        };
    }
}