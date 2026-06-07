import axios, { AxiosResponse } from 'axios';
import { Logger } from '../utils/logger';

const RETRY_STATUS_CODES = new Set([429, 502, 503, 504]);
const MAX_RETRIES = 3;
const BASE_RETRY_DELAY_MS = 1000;

class AxiosResponseWrapper {
    constructor(private response: AxiosResponse) {}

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
    // init() kept for backward compatibility — Axios needs no context setup
    async init(): Promise<void> {}

    async send(requestOptions: any): Promise<AxiosResponseWrapper> {
        const { url, method, headers, body } = requestOptions;

        Logger.request(method, url, headers, body);

        let response!: AxiosResponse;

        for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
            response = await axios({
                url,
                method,
                headers,
                data: body,
                // Don't throw on 4xx/5xx — let tests assert the status themselves
                validateStatus: () => true
            });

            if (!RETRY_STATUS_CODES.has(response.status) || attempt === MAX_RETRIES) {
                break;
            }

            const delay = BASE_RETRY_DELAY_MS * attempt;
            Logger.warn(`Attempt ${attempt} received ${response.status} for ${method.toUpperCase()} ${url} — retrying in ${delay}ms`);
            await new Promise(r => setTimeout(r, delay));
        }

        Logger.response(response.status, url, response.data);
        return new AxiosResponseWrapper(response);
    }
}