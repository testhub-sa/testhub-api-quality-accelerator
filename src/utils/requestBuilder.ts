import { TokenManager } from './tokenManager';
import { AuthStrategy } from '../auth/AuthStrategy';
import { TemplateEngine } from './templateEngine';
import { ContextStore } from './contextStore';

export class RequestBuilder {

    static async build(data: any, baseUrl: string, auth?: AuthStrategy) {

        const context = ContextStore.getAll();
        const headers: Record<string, string> = {
            ...(data.headers ? TemplateEngine.resolve(data.headers, context) : {})
        };

        if (auth) {
            await auth.applyAuth(headers);
        } else {
            if (process.env.API_KEY) {
                headers['x-api-key'] = process.env.API_KEY;
            }

            if (TokenManager.getToken()) {
                headers['Authorization'] = `Bearer ${TokenManager.getToken()}`;
            }

            if (process.env.BASIC_USERNAME && process.env.BASIC_PASSWORD) {
                const encoded = Buffer.from(`${process.env.BASIC_USERNAME}:${process.env.BASIC_PASSWORD}`).toString('base64');
                headers['Authorization'] = `Basic ${encoded}`;
            }

            if (process.env.AUTH_TOKEN && process.env.AUTH_HEADER_NAME) {
                headers[process.env.AUTH_HEADER_NAME] = process.env.AUTH_TOKEN;
            }
        }

        // Resolve template variables in endpoint before building the URL
        const resolvedEndpoint = TemplateEngine.resolve(data.endpoint, context);
        const url = new URL(`${baseUrl}${resolvedEndpoint}`);

        if (process.env.API_KEY_QUERY) {
            url.searchParams.set('api_key', process.env.API_KEY_QUERY);
        }

        // Resolve template variables in request body
        const resolvedBody = data.requestBody
            ? TemplateEngine.resolve(data.requestBody, context)
            : undefined;

        return {
            url: url.toString(),
            method: data.method,
            headers,
            body: resolvedBody
        };
    }
}
