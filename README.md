# API Test Framework

A reusable, data-driven API automation framework built with **TypeScript**, **Playwright**, and **Axios**, designed for MuleSoft, generic REST, and future Salesforce APIs.

---

## Table of Contents

- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Running Tests](#running-tests)
- [Environment Configuration](#environment-configuration)
- [Authentication](#authentication)
- [Test Data](#test-data)
- [Response Validation](#response-validation)
- [Mock Server](#mock-server)
- [Reporting](#reporting)
- [CI/CD](#cicd)
- [Adding New Tests](#adding-new-tests)

---

## Tech Stack

| Library | Version | Purpose |
|---|---|---|
| `@playwright/test` | ^1.59.1 | Test runner and assertions |
| `axios` | ^1.17.0 | HTTP client with retry logic |
| `typescript` | ^6.0.3 | Type safety |
| `ajv` | ^8.20.0 | JSON Schema validation |
| `xlsx` | ^0.18.5 | Excel test data loading |
| `js-yaml` | ^4.1.1 | YAML test data loading |
| `swagger-parser` | ^10.0.3 | OpenAPI contract parsing |
| `openapi-response-validator` | ^12.1.3 | Contract validation |
| `ortoni-report` | ^4.0.8 | HTML test reports |
| `allure-playwright` | ^3.7.1 | Allure report integration |
| `dotenv` | ^17.4.2 | Environment variable management |
| `cross-env` | ^10.1.0 | Cross-platform env variables |

---

## Project Structure

```
api-test-framework/
├── src/
│   ├── auth/
│   │   ├── AuthStrategy.ts              # Interface for all auth strategies
│   │   ├── ApiKeyAuth.ts                # API Key header auth
│   │   ├── BasicAuth.ts                 # Basic Auth (Base64 username:password)
│   │   ├── OAuth2ClientCredentials.ts   # OAuth2 client credentials grant
│   │   └── AuthStrategyResolver.ts      # Maps authType string → strategy class
│   ├── client/
│   │   └── apiClient.ts                 # Axios HTTP client with retry logic
│   ├── utils/
│   │   ├── requestBuilder.ts            # Builds request objects with auth + headers
│   │   ├── dataLoader.ts                # Loads YAML / Excel / Mock Excel test data
│   │   ├── tokenManager.ts              # Token extraction, caching, persistence
│   │   ├── responseValidator.ts         # Basic status + field validation
│   │   ├── smartComparator.ts           # Advanced response comparison (15+ operators)
│   │   ├── schemaValidator.ts           # AJV JSON Schema validation
│   │   ├── logger.ts                    # File + console request/response logger
│   │   └── reportHelper.ts              # Attaches request/response to Ortoni report
│   ├── services/
│   │   └── userService.ts               # Token and user ID extractors
│   └── validators/
│       └── contractValidator.ts         # OpenAPI contract validation
├── tests/api/
│   ├── user.spec.ts                     # YAML-driven login → get user flow
│   ├── generic.spec.ts                  # Multi-scenario YAML runner
│   ├── responsevalidate.spec.ts         # SmartComparator with YAML data
│   ├── userExcel.spec.ts                # Excel-driven user tests
│   ├── responsevalidateExcel.spec.ts    # Excel + SmartComparator
│   ├── crudExcel.spec.ts                # Excel-driven CRUD (GET/POST/PUT/DELETE)
│   └── mockServer.spec.ts               # Excel-driven mock server tests
├── mocks/
│   └── mock-server.ts                   # In-process HTTP mock server
├── config/
│   ├── config.ts                        # Environment config loader
│   └── env.yaml                         # Base URLs per environment
├── contracts/openapi/
│   └── user.yaml                        # OpenAPI spec for user endpoints
├── test-data/
│   ├── yaml/                            # YAML test scenarios
│   ├── excel/                           # Excel test data files
│   └── json/                            # Expected response files (SmartComparator)
├── reports/                             # Generated Ortoni reports (gitignored)
├── logs/                                # Runtime logs (gitignored)
├── .env                                 # Secrets (gitignored)
├── .gitignore
├── playwright.config.ts
├── tsconfig.json
└── package.json
```

---

## Setup

### Prerequisites
- Node.js 18+
- npm

### Install

```bash
npm install
npx playwright install --with-deps chromium
```

### Configure environment

Create a `.env` file in the project root:

```env
API_KEY=your_api_key_here

# Basic Auth (optional)
BASIC_USERNAME=your_username
BASIC_PASSWORD=your_password

# OAuth2 Client Credentials (optional — for MuleSoft)
OAUTH2_TOKEN_URL=https://your-domain/oauth/token
CLIENT_ID=your_client_id
CLIENT_SECRET=your_client_secret
OAUTH2_SCOPE=read:api

# Custom header auth (optional)
AUTH_TOKEN=your_token
AUTH_HEADER_NAME=X-Auth-Token

# API Key as query param (optional)
API_KEY_QUERY=your_key
```

---

## Running Tests

### Run all tests

```bash
npm run test:dev     # dev environment
npm run test:qa      # qa environment
```

### Run a specific spec file

```bash
npx cross-env ENV=dev npx playwright test tests/api/crudExcel.spec.ts
npx cross-env ENV=qa npx playwright test tests/api/mockServer.spec.ts
```

### Run tests matching a name

```bash
npx cross-env ENV=dev npx playwright test --grep "Get User"
```

> **Do not pass `--reporter` on the command line** — it overrides the Ortoni reporter configured in `playwright.config.ts`.

---

## Environment Configuration

Environments are defined in `config/env.yaml`:

```yaml
dev:
  baseUrl: https://your-dev-api.com

qa:
  baseUrl: https://your-qa-api.com

sit:
  baseUrl: https://your-sit-api.com
```

`Config.getEnv()` resolution order:
1. `process.env.BASE_URL` — CI/CD override (highest priority)
2. `config/env.yaml[ENV]` — environment-specific base URL
3. Throws a clear error if the environment key is not found

---

## Authentication

Authentication is handled through a pluggable strategy pattern.

### Available strategies

| `authType` | Class | Credentials source |
|---|---|---|
| `apikey` | `ApiKeyAuth` | `API_KEY` env var, header `x-api-key` |
| `basic` | `BasicAuth` | `BASIC_USERNAME` / `BASIC_PASSWORD` env vars |
| `oauth2` | `OAuth2ClientCredentials` | `OAUTH2_TOKEN_URL` / `CLIENT_ID` / `CLIENT_SECRET` env vars |
| `none` | No-op | No auth headers added |
| _(empty)_ | RequestBuilder defaults | `API_KEY` header + `TokenManager` Bearer token |

### Using in a spec file

```typescript
import { AuthStrategyResolver } from '../../src/auth/AuthStrategyResolver';
import { OAuth2ClientCredentials } from '../../src/auth/OAuth2ClientCredentials';

// From authType string (driven by Excel or YAML)
const auth = AuthStrategyResolver.resolve('oauth2');

// Or instantiate directly with custom config
const auth = new OAuth2ClientCredentials({
    tokenUrl:     'https://api.example.com/oauth/token',
    clientId:     process.env.CLIENT_ID!,
    clientSecret: process.env.CLIENT_SECRET!,
    scope:        'read:orders'
});

const request = await RequestBuilder.build(step, env.baseUrl, auth);
```

### OAuth2 token caching

`OAuth2ClientCredentials` caches the access token in memory and reuses it until 30 seconds before expiry. No repeated token fetches within the same test run.

### Default auth fallback (RequestBuilder)

When no `AuthStrategy` is passed, `RequestBuilder` applies these in order:

```
1. x-api-key header         ← API_KEY env var
2. Authorization: Bearer    ← TokenManager (extracted from login step)
3. Authorization: Basic     ← BASIC_USERNAME + BASIC_PASSWORD env vars
4. Custom header            ← AUTH_HEADER_NAME + AUTH_TOKEN env vars
5. ?api_key= query param    ← API_KEY_QUERY env var (always appended)
```

---

## Test Data

### Excel format (CRUD / regular tests)

File: `test-data/excel/*.xlsx`

| Column | Required | Description |
|---|---|---|
| `name` | Yes | Test case name |
| `endpoint` | Yes | API path e.g. `/api/users/2` |
| `method` | Yes | `GET` / `POST` / `PUT` / `DELETE` / `PATCH` |
| `expectedStatus` | Yes | Expected HTTP status code |
| `requestBody` | No | JSON string for POST/PUT body |
| `expectedFile` | No | Path to SmartComparator JSON file |
| `authType` | No | `apikey` / `basic` / `oauth2` / `none` / _(empty)_ |
| `headers` | No | JSON string of custom request headers |

**Example row:**
```
name        : Create User
endpoint    : /api/users
method      : POST
expectedStatus: 201
requestBody : {"name":"morpheus","job":"leader"}
expectedFile: test-data/json/crud-create-user.json
authType    : oauth2
headers     : {"Content-Type":"application/json"}
```

### Mock Excel format

File: `test-data/excel/mock-tests.xlsx`

Includes all regular columns plus:

| Column | Description |
|---|---|
| `mockStatus` | HTTP status the mock server returns |
| `mockBody` | JSON string — mock response body |
| `mockHeaders` | JSON string — mock response headers |
| `mockDelayMs` | Simulated response delay in milliseconds |
| `flakyCallsToFail` | Number of initial 503 responses before success |
| `expectedHeaders` | JSON — response headers to assert |
| `expectedCallCount` | Assert how many times the server was called |
| `expectedMinDurationMs` | Assert minimum response duration |

### YAML format

```yaml
- name: Login API
  endpoint: /api/login
  method: POST
  headers:
    Content-Type: application/json
  requestBody:
    email: eve.holt@reqres.in
    password: cityslicka
  save:
    token: token          # extract and save to TokenManager
  expected:
    status: 200
    body:
      data.id: 2          # dot-notation for nested fields
    file: test-data/json/user-response.json   # SmartComparator file
```

---

## Response Validation

### SmartComparator

The `SmartComparator` validates response bodies against an expected JSON file using special operators.

**Usage:**
```typescript
import { SmartComparator } from '../../src/utils/smartComparator';

const expectedJson = JSON.parse(fs.readFileSync('test-data/json/my-expected.json', 'utf-8'));
SmartComparator.compare(actualBody, expectedJson);
```

**Supported operators:**

| Operator | Example | Validates |
|---|---|---|
| `__IGNORE__` | `"field": "__IGNORE__"` | Skip this field |
| `__NOT_NULL__` | `"field": "__NOT_NULL__"` | Not null and not undefined |
| `__DEFINED__` | `"field": "__DEFINED__"` | Exists, not null, not undefined |
| `__NOT_EMPTY__` | `"field": "__NOT_EMPTY__"` | Non-empty string / array / object |
| `__REGEX__:pattern` | `"email": "__REGEX__:.*@example.com"` | Matches regex |
| `__GT__:n` | `"age": "__GT__:18"` | Greater than n |
| `__GTE__:n` | `"count": "__GTE__:1"` | Greater than or equal to n |
| `__LT__:n` | `"price": "__LT__:100"` | Less than n |
| `__LTE__:n` | `"score": "__LTE__:10"` | Less than or equal to n |
| `__BETWEEN__:min,max` | `"id": "__BETWEEN__:1,1000"` | Inclusive range |
| `__CONTAINS__:val` | `"msg": "__CONTAINS__:success"` | String or array contains |
| `__STARTS_WITH__:val` | `"url": "__STARTS_WITH__:https"` | String prefix |
| `__ENDS_WITH__:val` | `"file": "__ENDS_WITH__:.jpg"` | String suffix |
| `__ONE_OF__:a,b,c` | `"status": "__ONE_OF__:active,inactive"` | Enum check |
| `__LENGTH__:n` | `"token": "__LENGTH__:32"` | Exact string or array length |
| `__ARRAY_CONTAINS__:val` | `"roles": "__ARRAY_CONTAINS__:admin"` | Array includes item |
| `__TYPE__:type` | `"id": "__TYPE__:number"` | JavaScript typeof check |

**Example expected JSON file:**
```json
{
    "data": {
        "id": "__GT__:0",
        "email": "__REGEX__:.*@example.com",
        "first_name": "__NOT_NULL__",
        "status": "__ONE_OF__:active,inactive",
        "avatar": "__STARTS_WITH__:https"
    },
    "meta": {
        "total": "__GTE__:1",
        "token": "__LENGTH__:32"
    }
}
```

### Schema Validation (AJV)

```typescript
import { SchemaValidator } from '../../src/utils/schemaValidator';

const schema = {
    type: 'object',
    required: ['id', 'email'],
    properties: {
        id:    { type: 'number' },
        email: { type: 'string', format: 'email' }
    }
};

SchemaValidator.validate(responseBody, schema);
```

### Contract Validation (OpenAPI)

```typescript
import { ContractValidator } from '../../src/validators/contractValidator';

await ContractValidator.validate(
    'contracts/openapi/user.yaml',
    '/api/users/2',
    'GET',
    200,
    responseBody
);
```

---

## Mock Server

The in-process mock server (`mocks/mock-server.ts`) starts and stops within a test suite — no external process needed.

### In a spec file

```typescript
import { MockServer } from '../../mocks/mock-server';

const mock = new MockServer(4010);

test.beforeAll(async () => {
    mock
        // Static response
        .addRoute('GET', '/api/users/1', {
            status: 200,
            body: { id: 1, name: 'George' },
            headers: { 'X-Request-Id': 'abc-123' },
            delayMs: 100
        })
        // Stateful handler — simulate flaky/retry behaviour
        .addRoute('GET', '/api/flaky', (callCount) =>
            callCount === 1
                ? { status: 503, body: { error: 'Unavailable' } }
                : { status: 200, body: { result: 'ok' } }
        );

    await mock.start();
});

test.afterAll(async () => await mock.stop());

test('retries on 503', async () => {
    // ... send request to mock.baseUrl
    expect(mock.callCount('GET', '/api/flaky')).toBe(2);
});
```

### Excel-driven mock tests

All mock routes, responses, and assertions are driven from `test-data/excel/mock-tests.xlsx`:

```typescript
const testData = DataLoader.loadMockExcel('test-data/excel/mock-tests.xlsx', 'MockTests');
const mock = new MockServer(4010);

test.beforeAll(async () => {
    for (const row of testData) {
        const { flakyCallsToFail, ...mockConfig } = row.mock;
        mock.addRoute(row.method, row.endpoint,
            flakyCallsToFail > 0
                ? (n) => n <= flakyCallsToFail ? { status: 503, body: {} } : mockConfig
                : mockConfig
        );
    }
    await mock.start();
});
```

---

## Reporting

Each test run generates a timestamped Ortoni HTML report:

```
reports/
└── ortoni-report-dev/
    └── 2026-06-07_11-30-52/
        └── index.html
```

### What appears in the report

- **Steps** — named `test.step()` blocks (Build Request, Send Request, Validate Status, etc.)
- **Annotations** — full request URL + body and response status + body, attached via `ReportHelper`
- **Logs** — all console output captured per test
- **Errors** — full stack traces with source location

### Attach request/response in any spec

```typescript
import { ReportHelper } from '../../src/utils/reportHelper';

test('my test', async ({}, testInfo) => {
    const request = await RequestBuilder.build(data, env.baseUrl, auth);
    ReportHelper.attachRequest(testInfo, request);

    const response = await client.send(request);
    const body = await response.json();
    ReportHelper.attachResponse(testInfo, response.status(), body);
});
```

---

## CI/CD

GitHub Actions runs tests against both `dev` and `qa` environments in parallel.

**Required GitHub Secrets:**

| Secret | Description |
|---|---|
| `API_KEY` | API key injected as `x-api-key` header |
| `BASE_URL_dev` | Base URL for dev environment |
| `BASE_URL_qa` | Base URL for QA environment |
| `CLIENT_ID` | OAuth2 client ID (if using OAuth2) |
| `CLIENT_SECRET` | OAuth2 client secret (if using OAuth2) |

**Workflow triggers:** push to `main`, pull requests to `main`

**Artifacts uploaded per run:**
- `allure-report-dev` / `allure-report-qa`
- `ortoni-report-dev` / `ortoni-report-qa`

---

## Adding New Tests

### 1. Excel-driven CRUD test

1. Add rows to `test-data/excel/crud-tests.xlsx` (sheet: `CRUD`)
2. Add expected JSON file to `test-data/json/` if using SmartComparator
3. Run: `npx cross-env ENV=dev npx playwright test tests/api/crudExcel.spec.ts`

### 2. New spec file

```typescript
import { test, expect } from '@playwright/test';
import { APIClient } from '../../src/client/apiClient';
import { RequestBuilder } from '../../src/utils/requestBuilder';
import { SmartComparator } from '../../src/utils/smartComparator';
import { AuthStrategyResolver } from '../../src/auth/AuthStrategyResolver';
import { ReportHelper } from '../../src/utils/reportHelper';
import { Config } from '../../config/config';

test.describe('My API Tests', () => {

    test('GET /api/resource → 200', async ({}, testInfo) => {
        const client = new APIClient();
        await client.init();
        const env = Config.getEnv();

        const auth = AuthStrategyResolver.resolve('oauth2'); // or 'apikey', 'basic', 'none'

        const request = await test.step('Build Request', () =>
            RequestBuilder.build(
                { endpoint: '/api/resource', method: 'GET' },
                env.baseUrl,
                auth
            )
        );
        ReportHelper.attachRequest(testInfo, request);

        const response = await test.step('Send Request', () => client.send(request));
        const body = await response.json();
        ReportHelper.attachResponse(testInfo, response.status(), body);

        await test.step('Validate Status', () => expect(response.status()).toBe(200));

        await test.step('Validate Body', () =>
            SmartComparator.compare(body, {
                id:    '__GT__:0',
                name:  '__NOT_NULL__',
                email: '__REGEX__:.*@example.com'
            })
        );
    });
});
```

### 3. Mock server test

1. Add rows to `test-data/excel/mock-tests.xlsx` (sheet: `MockTests`)
2. Add expected JSON files to `test-data/json/` if using SmartComparator
3. Run: `npx cross-env ENV=dev npx playwright test tests/api/mockServer.spec.ts`

---

## Key Design Principles

- **Reusable auth** — `AuthStrategy` pattern, resolve from Excel `authType` column
- **Data-driven** — YAML and Excel drive test scenarios; no test logic in data files
- **Credentials never in Excel** — only `authType` string; all secrets in `.env` / CI secrets
- **Retry built-in** — automatic exponential backoff on `429`, `502`, `503`, `504`
- **Token persistence** — `TokenManager` caches across Playwright workers via `.token-cache.json`
- **Isolated reports** — timestamped folder per run, never overwrites history
