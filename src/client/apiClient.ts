import axios, { AxiosResponse } from "axios";
import { Logger } from "../utils/logger";

const RETRY_STATUS_CODES = new Set([429, 502, 503, 504]);
const MAX_RETRIES = 3;
const BASE_RETRY_DELAY_MS = 10000;

class AxiosResponseWrapper {
    readonly elapsedMs: number;

    constructor(
        private response: AxiosResponse,
        elapsedMs: number
    ) {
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

    /** Response body decoded as UTF-8 text (handles Buffer / ArrayBuffer / string / object). */
    async text(): Promise<string> {
        const data = this.response.data;
        if (Buffer.isBuffer(data)) return data.toString("utf8");
        if (data instanceof ArrayBuffer) return Buffer.from(data).toString("utf8");
        if (typeof data === "string") return data;
        return JSON.stringify(data);
    }

    /** Response body as a Buffer (for binary responses fetched with responseType: 'arraybuffer'). */
    buffer(): Buffer {
        const data = this.response.data;
        if (Buffer.isBuffer(data)) return data;
        if (data instanceof ArrayBuffer) return Buffer.from(data);
        if (typeof data === "string") return Buffer.from(data);
        return Buffer.from(JSON.stringify(data));
    }

    /** Bare, lower-case response media type (parameters like charset stripped). */
    contentType(): string {
        const h = this.response.headers as Record<string, string>;
        const raw = h["content-type"] ?? h["Content-Type"] ?? "";
        return raw.split(";")[0].trim().toLowerCase();
    }

    /**
     * Returns the raw Axios response.
     */
    raw(): AxiosResponse {
        return this.response;
    }
}

export class APIClient {
    async init(): Promise<void> {}

    async send(requestOptions: any): Promise<AxiosResponseWrapper> {

        if (!requestOptions) {
            throw new Error(
                "APIClient.send() received undefined requestOptions"
            );
        }

        const {
            url,
            method,
            headers = {},
            body,
            responseType,
        } = requestOptions;

        if (!method) {
            throw new Error(
                `Request method is undefined.\n${JSON.stringify(
                    requestOptions,
                    null,
                    2
                )}`
            );
        }

        if (!url) {
            throw new Error(
                `Request URL is undefined.\n${JSON.stringify(
                    requestOptions,
                    null,
                    2
                )}`
            );
        }

        Logger.request(method, url, headers, body);

        let response!: AxiosResponse;

        const start = Date.now();

        for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {

            response = await axios({
                url,
                method: method.toUpperCase(),
                headers,
                data: body,
                responseType,
                validateStatus: () => true
            });

            if (
                !RETRY_STATUS_CODES.has(response.status) ||
                attempt === MAX_RETRIES
            ) {
                break;
            }

            const delay = BASE_RETRY_DELAY_MS * attempt;

            Logger.warn(
                `Attempt ${attempt} received ${response.status} for ${method.toUpperCase()} ${url} - retrying in ${delay}ms`
            );

            await new Promise(resolve => setTimeout(resolve, delay));
        }

        const elapsedMs = Date.now() - start;

        Logger.response(response.status, url, response.data);

        const bodyForLog = Buffer.isBuffer(response.data)
            ? `<Buffer ${response.data.length} bytes>`
            : response.data instanceof ArrayBuffer
                ? `<ArrayBuffer ${response.data.byteLength} bytes>`
                : JSON.stringify(response.data, null, 2);

        console.log("\n========== API RESPONSE ==========");
        console.log("Status :", response.status);
        console.log("Headers:", JSON.stringify(response.headers, null, 2));
        console.log("Body:");
        console.log(bodyForLog);
        console.log("Elapsed:", elapsedMs + " ms");
        console.log("==================================\n");

        return new AxiosResponseWrapper(response, elapsedMs);
    }
}
