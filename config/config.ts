import yaml from 'js-yaml';
import fs from 'fs';

export class Config {
    static getEnv() {
        // CI/CD or local override takes precedence over the YAML config
        if (process.env.BASE_URL) {
            return { baseUrl: process.env.BASE_URL };
        }

        const env = process.env.ENV || 'dev';
        const file: any = yaml.load(fs.readFileSync('config/env.yaml', 'utf-8'));
        const config = file[env];

        if (!config) {
            throw new Error(`No config found for environment "${env}" in config/env.yaml`);
        }

        return config;
    }
}