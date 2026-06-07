import { TokenManager } from './tokenManager';
import { AuthStrategy } from '../auth/AuthStrategy';

export class RequestBuilder {

    static async build(data: any, baseUrl: string, auth?: AuthStrategy) {

        const headers: Record<string, string> = { ...(data.headers || {}) };

        if (auth) {
            await auth.applyAuth(headers);
        } else {
            // 1. API Key header — set API_KEY in .env
            if (process.env.API_KEY) {
                headers['x-api-key'] = process.env.API_KEY;
            }

            // 2. Bearer token — set by TokenManager after login step
            if (TokenManager.getToken()) {
                headers['Authorization'] = `Bearer ${TokenManager.getToken()}`;
            }

            // 3. Basic Auth — set BASIC_USERNAME and BASIC_PASSWORD in .env
            if (process.env.BASIC_USERNAME && process.env.BASIC_PASSWORD) {
                const encoded = Buffer.from(`${process.env.BASIC_USERNAME}:${process.env.BASIC_PASSWORD}`).toString('base64');
                headers['Authorization'] = `Basic ${encoded}`;
            }

            // 4. Custom token header — set AUTH_TOKEN and AUTH_HEADER_NAME in .env
            //    e.g. AUTH_HEADER_NAME=X-Auth-Token, AUTH_TOKEN=abc123
            if (process.env.AUTH_TOKEN && process.env.AUTH_HEADER_NAME) {
                headers[process.env.AUTH_HEADER_NAME] = process.env.AUTH_TOKEN;
            }
        }

        // 5. API Key query param — set API_KEY_QUERY in .env
        //    Appended to the URL regardless of auth strategy
        const url = new URL(`${baseUrl}${data.endpoint}`);
        if (process.env.API_KEY_QUERY) {
            url.searchParams.set('api_key', process.env.API_KEY_QUERY);
        }

        return {
            url: url.toString(),
            method: data.method,
            headers,
            body: data.requestBody
        };
    }
}