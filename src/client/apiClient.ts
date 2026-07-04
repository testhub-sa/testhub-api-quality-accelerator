import axios, { AxiosResponse } from 'axios';
import { Logger } from '../utils/logger';

const RETRY_STATUS_CODES = new Set([429, 502, 503, 504]);
const MAX_RETRIES = 3;
const BASE_RETRY_DELAY_MS = 1000;

class AxiosResponseWrapper {
    readonly elapsedMs: number;

    constructor(private response: AxiosResponse, elapsedMs: number) {
        this.elapsedMs = elapsedMs;
    }

    status(): number {
        return this.response.status;
    }

    async json(): Promise<any> {
        return this.response.data;
    }

    headers(): Record<string, string> {
        return this.response.headers as Record<string, string>;
    }
}

export class APIClient {
    async init(): Promise<void> {}

    async send(requestOptions: any): Promise<AxiosResponseWrapper> {
        const { url, method, headers, body } = requestOptions;

        Logger.request(method, url, headers, body);

        let response!: AxiosResponse;
        const start = Date.now();

        for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
            response = await axios({
                url,
                method,
                headers,
                data: body,
                validateStatus: () => true
            });

            if (!RETRY_STATUS_CODES.has(response.status) || attempt === MAX_RETRIES) {
                break;
            }

            const delay = BASE_RETRY_DELAY_MS * attempt;
            Logger.warn(`Attempt ${attempt} received ${response.status} for ${method.toUpperCase()} ${url} — retrying in ${delay}ms`);
            await new Promise(r => setTimeout(r, delay));
        }

        const elapsedMs = Date.now() - start;
        Logger.response(response.status, url, response.data);
        return new AxiosResponseWrapper(response, elapsedMs);
    }
}
