# Development Standards

- Trunk protection: changes enter `develop` through pull requests; `main` receives releases.
- Python requires type hints, Ruff and pytest.
- TypeScript uses strict mode, ESLint and Vitest.
- Every defect fix requires a regression test.
- API-breaking changes require a versioned endpoint or migration plan.
- Secrets never enter source control.
- Database migrations must be reversible unless explicitly documented.
