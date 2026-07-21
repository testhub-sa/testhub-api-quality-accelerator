// import { TokenManager } from './tokenManager';
// import { AuthStrategy } from '../auth/AuthStrategy';
// import { TemplateEngine } from './templateEngine';
// import { ContextStore } from './contextStore';

// export class RequestBuilder {

//     static async build(data: any, baseUrl: string, auth?: AuthStrategy) {

//         const context = ContextStore.getAll();
//         const headers: Record<string, string> = {
//             ...(data.headers ? TemplateEngine.resolve(data.headers, context) : {})
//         };

//         if (auth) {
//             await auth.applyAuth(headers);
//         } else {
//             if (process.env.API_KEY) {
//                 headers['x-api-key'] = process.env.API_KEY;
//             }

//             if (TokenManager.getToken()) {
//                 headers['Authorization'] = `Bearer ${TokenManager.getToken()}`;
//             }

//             if (process.env.BASIC_USERNAME && process.env.BASIC_PASSWORD) {
//                 const encoded = Buffer.from(`${process.env.BASIC_USERNAME}:${process.env.BASIC_PASSWORD}`).toString('base64');
//                 headers['Authorization'] = `Basic ${encoded}`;
//             }

//             if (process.env.AUTH_TOKEN && process.env.AUTH_HEADER_NAME) {
//                 headers[process.env.AUTH_HEADER_NAME] = process.env.AUTH_TOKEN;
//             }
//         }

//         // Resolve template variables in endpoint before building the URL
//         const resolvedEndpoint = TemplateEngine.resolve(data.endpoint, context);
//         const url = new URL(`${baseUrl}${resolvedEndpoint}`);

//         if (process.env.API_KEY_QUERY) {
//             url.searchParams.set('api_key', process.env.API_KEY_QUERY);
//         }

//         // Resolve template variables in request body
//         const resolvedBody = data.requestBody
//             ? TemplateEngine.resolve(data.requestBody, context)
//             : undefined;

//         return {
//             url: url.toString(),
//             method: data.method,
//             headers,
//             body: resolvedBody
//         };
//     }
// }
import { TokenManager } from './tokenManager';
import { AuthStrategy } from '../auth/AuthStrategy';
import { TemplateEngine } from './templateEngine';
import { ContextStore } from './contextStore';

export class RequestBuilder {

    static async build(data: any, baseUrl: string, auth?: AuthStrategy) {
        const context = ContextStore.getAll();
        //-------------------------------------------------
        // Support BOTH Excel and Framework naming
        //-------------------------------------------------
        const endpoint = data.endpoint ?? data.Endpoint ?? '';
        const method = data.method ?? data.Method ?? 'GET';
        //-------------------------------------------------
        // Build Headers
        //-------------------------------------------------
        const headers: Record<string, string> = {};
        if (data.headers) {
            Object.assign(headers, TemplateEngine.resolve(data.headers, context));
        }
        // Excel columns
        if (data.ContentType) {
            headers['Content-Type'] = data.ContentType;
        }
        if (data.Accept) {
            headers['Accept'] = data.Accept;
        }

        //-------------------------------------------------
        // Authentication
        //-------------------------------------------------

        // if (auth) {

        //     await auth.applyAuth(headers);

        // } else {

        //     if (process.env.API_KEY) {
        //         headers['x-api-key'] = process.env.API_KEY;
        //     }

        //     const token = TokenManager.getToken();

        //     if (token) {
        //         headers['Authorization'] = `Bearer ${token}`;
        //     }

        //     if (
        //         process.env.BASIC_USERNAME &&
        //         process.env.BASIC_PASSWORD
        //     ) {

        //         const encoded = Buffer.from(
        //             `${process.env.BASIC_USERNAME}:${process.env.BASIC_PASSWORD}`
        //         ).toString('base64');

        //         headers['Authorization'] = `Basic ${encoded}`;
        //     }

        //     if (
        //         process.env.AUTH_TOKEN &&
        //         process.env.AUTH_HEADER_NAME
        //     ) {
        //         headers[
        //             process.env.AUTH_HEADER_NAME
        //         ] = process.env.AUTH_TOKEN;
        //     }
        // }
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

        // //-------------------------------------------------
        // // Resolve endpoint
        // //-------------------------------------------------

        // const resolvedEndpoint = TemplateEngine.resolve(
        //     endpoint,
        //     context
        // );

        // const url = new URL(
        //     resolvedEndpoint,
        //     baseUrl
        // );

        if (process.env.API_KEY_QUERY) {
            url.searchParams.set(
                'api_key',
                process.env.API_KEY_QUERY
            );
        }

        //-------------------------------------------------
        // Resolve Body
        //-------------------------------------------------

        const body =
            data.requestBody
                ? TemplateEngine.resolve(
                      data.requestBody,
                      context
                  )
                : undefined;

        //-------------------------------------------------
        // Debug
        //-------------------------------------------------

        console.log('========== REQUEST ==========');
        console.log({
            method,
            url: url.toString(),
            expectedStatus:
                data.expected?.status ??
                data.ExpectedStatus,
            headers,
            body
        });
        console.log('=============================');

        //-------------------------------------------------
        // Return
        //-------------------------------------------------

        return {
            url: url.toString(),
            method,
            headers,
            body
        };
    }
}