// src/requestPayload/complex/usersXml.data.ts

import { readTestDataFromExcel } from '../../utils/excelUtils';

type ExcelTestData = Record<string, any>;

const FIELDS = ["name", "job"];

export default class UsersXml {

    private async getData(excelName: string, sheetName: string, testName: string): Promise<ExcelTestData> {
        return await readTestDataFromExcel(excelName, sheetName, testName);
    }

    async createUsersXml(excelName: string, sheetName: string, testName: string): Promise<string> {
        const data = await this.getData( excelName, sheetName, testName);
        return `<?xml version="1.0" encoding="UTF-8"?>
            <User>
                <name>${data.name}</name>
                <job>${data.job}</job>
            </User>`;
    }

    async mandatoryOnly(excelName: string, sheetName: string, testName: string): Promise<string> {
        const data = await this.getData(excelName, sheetName, testName);
        return `<?xml version="1.0" encoding="UTF-8"?>
            <User>
                <name>${data.name}</name>
                <job>${data.job}</job>
            </User>`;
    }

    async emptyPayload(): Promise<string> {
        return `<?xml version="1.0" encoding="UTF-8"?>
            <User>
            </User>`;
    }

    async missingField(excelName: string, sheetName: string, testName: string): Promise<string> {
        const data = await this.getData(excelName, sheetName, testName);
        let xml = `<?xml version="1.0" encoding="UTF-8"?>
            <User>
            `;

        if (data.name)
            xml += `    <name>${data.name}</name>\n`;

        if (data.job)
            xml += `    <job>${data.job}</job>\n`;

        xml += `</User>`;

        return xml;
    }

    async invalidField(excelName: string, sheetName: string, testName: string): Promise<string> {
        const data = await this.getData(excelName, sheetName, testName);
        return `<?xml version="1.0" encoding="UTF-8"?>
            <User>
                <name>${data.name === "defect" ? "###INVALID###" : data.name}</name>
                <job>${data.job === "defect" ? "###INVALID###" : data.job}</job>
            </User>`;
    }

    async invalidXml(): Promise<string> {
        return `<?xml version="1.0" encoding="UTF-8"?>
            <User>
                <name>morpheus</name>
                <job>leader
            </User>`;
    }

    async build(excelName: string, sheetName: string, testName: string, payloadMethod: string): Promise<any> {
        switch (payloadMethod) {
            case "createUsersXml":
                return await this.createUsersXml(excelName, sheetName, testName);
            case "mandatoryOnly":
                return await this.mandatoryOnly(excelName, sheetName, testName);
            case "emptyPayload":
                return await this.emptyPayload();
            case "missingField":
                return await this.missingField(excelName, sheetName, testName);
            case "invalidField":
                return await this.invalidField(excelName, sheetName, testName);
            case "invalidXml":
                return await this.invalidXml();
            default:
                throw new Error(`Unknown Payload Method: ${payloadMethod}`);
        }
    }
}