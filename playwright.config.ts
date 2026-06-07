import { defineConfig } from '@playwright/test';
import dotenv from 'dotenv';

dotenv.config();

const env = process.env.ENV || 'dev';
const timestamp = new Date().toISOString().replace(/[:.]/g, '-').replace('T', '_').slice(0, 19);
const reportFolder = `reports/ortoni-report-${env}/${timestamp}`;

// Expose to SummaryReporter so it can inject into the Ortoni HTML after the run
process.env.ORTONI_REPORT_FOLDER = reportFolder;

export default defineConfig({
    testDir: './tests',
    reporter: [
        ['list'],
        ['ortoni-report', {
            folderPath: reportFolder,
            filename: 'index.html',
            title: `API Test Report (${env.toUpperCase()}) — ${timestamp}`,
            open: 'never',
            projectName: 'API Test Framework',
            authorName: 'Dhanapal Vijayaraghavan',
            testType: 'API Regression',
            showProject: true,
            showTags: true,
            saveHistory: true,
            meta: {
                Environment: env.toUpperCase(),
                Framework: 'Playwright + Axios',
                Language: 'TypeScript'
            }
        }],
        ['./src/reporters/summaryReporter.ts']
    ],
    use: {
        baseURL: process.env.BASE_URL
    }
});