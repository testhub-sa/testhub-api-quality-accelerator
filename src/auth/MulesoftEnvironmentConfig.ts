import dotenv from 'dotenv';

dotenv.config();

export type MulesoftEnvironment = 'dev' | 'sit' | 'uat' | 'prod';

export interface MulesoftAuthConfig {
    environment: MulesoftEnvironment;
    tokenUrl: string;
    clientId: string;
    clientSecret: string;
    scope?: string;
}

function getRequiredEnv(name: string): string {
    const value = process.env[name];

    if (!value || value.trim() === '') {
        throw new Error(
            `Missing required environment variable: ${name}`
        );
    }

    return value.trim();
}

function getOptionalEnv(name: string): string | undefined {
    const value = process.env[name];

    if (!value || value.trim() === '') {
        return undefined;
    }

    return value.trim();
}

export function getMulesoftEnvironment(): MulesoftEnvironment {
    const environment = (
        process.env.ENVIRONMENT || 'dev'
    ).toLowerCase();

    const supportedEnvironments: MulesoftEnvironment[] = [
        'dev',
        'sit',
        'uat',
        'prod'
    ];

    if (!supportedEnvironments.includes(environment as MulesoftEnvironment)) {
        throw new Error(
            `Unsupported MuleSoft environment: "${environment}". ` +
            `Supported environments are: ${supportedEnvironments.join(', ')}`
        );
    }

    return environment as MulesoftEnvironment;
}

export function getMulesoftAuthConfig(): MulesoftAuthConfig {
    const environment = getMulesoftEnvironment();

    const prefix = `MULESOFT_${environment.toUpperCase()}`;

    const tokenUrl = getRequiredEnv(
        `${prefix}_TOKEN_URL`
    );

    const clientId = getRequiredEnv(
        `${prefix}_CLIENT_ID`
    );

    const clientSecret = getRequiredEnv(
        `${prefix}_CLIENT_SECRET`
    );

    const scope = getOptionalEnv(
        `${prefix}_SCOPE`
    );

    return {
        environment,
        tokenUrl,
        clientId,
        clientSecret,
        scope
    };
}