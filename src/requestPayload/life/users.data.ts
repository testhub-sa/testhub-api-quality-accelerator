import { readTestDataFromExcel } from '../../utils/excelUtils';

type ExcelTestData = Record<string, any>;

export default class Users {
    private async getData(excelName: string, sheetName: string, testName: string): Promise<ExcelTestData> {
        return await readTestDataFromExcel(excelName, sheetName, testName);
    }

    async createUser(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {
        const data = await this.getData(excelName, sheetName, testName);
        return {
            name: data.name,
            job: data.job
        };
    }

    async updateUser(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {
        const data = await this.getData(excelName, sheetName, testName);
        return {
            name: data.name,
            job: data.job
        };
    }

    async mandatoryOnly(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {
        const data = await this.getData(excelName, sheetName, testName);
        return {
            name: data.name,
            job: data.job
        };
    }

    async emptyPayload(): Promise<Record<string, any>> {
        return {};
    }

    async missingField(excelName: string,sheetName: string, testName: string): Promise<Record<string, any>> {
        const data = await this.getData(excelName, sheetName, testName);
        const payload: Record<string, any> = {
            name: data.name,
            job: data.job
        };
        if (data.MissingField) {
            delete payload[data.MissingField];
        }
        return payload;
    }

    async invalidField(excelName: string, sheetName: string, testName: string): Promise<Record<string, any>> {
        const data = await this.getData(excelName, sheetName, testName);
        const payload: Record<string, any> = {
            name: data.name,
            job: data.job
        };
        if (data.InvalidField) {
            payload[data.InvalidField] = data.InvalidValue ?? 'defect';
        }
        return payload;
    }

    async invalidJson(): Promise<string> {
        return `{
            "name":"morpheus",
            "job":"leader"
        `;
    }

    async build(excelName: string, sheetName: string, testName: string, payloadMethod: string): Promise<any> {
        switch (payloadMethod) {
            case 'createUser':
                return await this.createUser(excelName, sheetName, testName);
            case 'updateUser':
                return await this.updateUser(excelName, sheetName, testName);
            case 'mandatoryOnly':
                return await this.mandatoryOnly(excelName, sheetName, testName);
            case 'emptyPayload':
                return await this.emptyPayload();
            case 'missingField':
                return await this.missingField(excelName, sheetName, testName);
            case 'invalidField':
                return await this.invalidField(excelName, sheetName, testName);
            case 'invalidJson':
                return await this.invalidJson();
            default:
                throw new Error(
                    `Unknown Payload Method : ${payloadMethod}`
                );
        }
    }
}