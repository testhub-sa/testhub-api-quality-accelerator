# API Automation Framework

> **Working on the Automation Studio?** Start with `TESTHUB_TASK_BRIEF.md` in the
> repo root — it has the step-by-step plan, the current verified/unverified
> state, and the open decisions. Supporting docs: `SPEC_GAP.md` (what does not
> yet match spec) and `docs/thabiso-spec.txt` (the raw spec).

## Purpose

Reusable API Automation Framework built using:

- TypeScript
- Playwright
- Axios
- Ortoni Reporting

## Current Goal

Refactor the framework to support:

- MuleSoft APIs
- Generic REST APIs
- Future Salesforce APIs
- Future UI integration

## Design Principles

- Reusable components
- Generic request execution
- Centralized authentication
- Environment-driven configuration
- Excel-driven test data
- Minimal code duplication

## Current Structure

src/
tests/
testdata/
reports/

## Future Enhancements

- Dynamic payload generation
- Frontend UI
- AI-assisted test generation

## Coding Standards

- Use TypeScript interfaces
- Use async/await
- Avoid hardcoded values
- Keep business logic separate from tests