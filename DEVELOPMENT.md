# Development guide

## Offline development prerequisites

For Phase 06, use the [local GraphRAG guide](graphrag/README.md) to install the pinned CPU encoder and run the offline benchmark. The live evidence tests use the Phase 05 projection and the source CSV. Keep model files and case reports under the ignored `datasets/` directory.

For Phase 05, follow the [Neo4j setup and integration test guide](graph_intelligence/README.md). The graph driver is pinned separately. Rebuilding the historical graph requires the Phase 02 Sparkov CSV. The graph feature experiment uses the Phase 03 environment and validation split.

For Phases 03–04, use the [ML setup and test commands](ml_engine/README.md) with CPython 3.10 and the Windows x64 dependency lock. Keep this environment separate from the standard-library data tests. Direct dependencies are in `ml_engine/pyproject.toml`. Regenerate the lock from a clean environment after dependency changes and repeat the ML and data tests.

Use Git and Python 3.10+ for the [offline pipeline](data_engineering/README.md). Python's standard library covers the CLI and tests. No external data, credentials, database or container runtime are required for the demo. Mermaid support is useful for the [architecture diagrams](ARCHITECTURE.md).

### Tool inventory and proposed compatibility

Observed on Windows on 2026-12-28. The Phase 02 suite passed on both installed Python versions. Future application targets remain subject to dependency and CI tests.

| Tool | Observed locally | Compatibility plan |
| --- | --- | --- |
| Git | 2.53.0.windows.2 | Use 2.23 or newer for the branch commands below |
| Python | 3.14.3 default, 3.10.11 also installed | 3.10+ for data preparation. ML tested on 3.10.11. |
| Node.js | 25.9.0 | Target Node.js 24.x for frontend work |
| npm | 11.12.1 | Target npm 11.x with a committed lockfile |
| Docker | CLI unavailable | Validate Docker Engine and Compose v2 when containers are introduced |

The initial diagram checks used Mermaid 11.17.2 in a temporary browser test environment.

## Checkout and branch policy

Use the [README clone instructions](README.md) for a new checkout. In an existing clone, inspect local edits and the remote before switching. Preserve uncommitted work first.

```sh
git status --short --branch
git remote -v
git fetch origin
git switch development
git pull --ff-only origin development
```

The expected origin is [hrushikesh02-hub/SENTINEL-X-Agentic-AI-for-Real-Time-Financial-Fraud-Detection](https://github.com/hrushikesh02-hub/SENTINEL-X-Agentic-AI-for-Real-Time-Financial-Fraud-Detection). Use a credential manager or SSH agent for authentication. Keep credentials out of remote URLs and terminal transcripts.

| Branch | Purpose |
| --- | --- |
| `main` | Stable baseline. Promote reviewed milestones through pull requests. |
| `development` | Integration branch for approved phase work. |
| `docs/*`, `feat/*`, `fix/*`, `chore/*` | Short-lived changes based on current development. Target development for review. |

These are team conventions. Repository enforcement settings are separate. Avoid rewriting shared history, force pushes and unrelated changes.

## Environment and dependency management

The root `.env.example` describes anticipated settings. Leave it unpopulated in Git. No component reads it in this phase. When a service supplies a configuration contract, copy the template to an ignored local `.env` and fill only its required settings. Check with `git check-ignore .env`. Use separate deployment secrets for shared environments.

Keep database connection strings, JWT signing material and provider keys server-side. Expose only public endpoints to the browser. Match allowed origins to the actual frontend origin and use HTTPS and WSS outside local development.

- **Python.** Create a local `.venv` using the interpreter selected by the module. Declare direct dependencies in `pyproject.toml`, separate runtime and development requirements, and commit a reproducible lockfile when the packaging tool is selected. Keep model tooling out of the API environment where practical.
- **Frontend.** Initialize `frontend/package.json` during frontend development. Commit `package-lock.json` with manifest changes and use `npm ci` for clean installs once both exist.
- **Infrastructure.** Introduce versioned container definitions, migrations and startup checks alongside the services they support. Keep volumes and generated artifacts outside Git.

## Coding and testing conventions

Use UTF-8 and review line-ending changes. Use typed Python interfaces, snake_case for Python modules and functions, and PascalCase for classes. Plan for strict TypeScript, PascalCase components and camelCase values. Validate input at boundaries, define units and timestamps explicitly, and use stable IDs in structured logs. Exclude personal data and secrets from exceptions and diagnostics.

Keep fast deterministic unit tests near the owning component. Place shared fixtures, integration and end-to-end checks under [tests/](tests/README.md). Include negative cases, replay behavior, authorization failures and time boundaries. Use synthetic data and isolate external providers. Record experiment methodology separately from software tests.

From the repository root, run `python -m unittest discover -s tests -v` for the [data tests](tests/README.md). For documentation changes, check relative links with case-sensitive paths, render each changed Mermaid block, and run the checks below. A successful ignore check prints the first two paths only.

```sh
git check-ignore --no-index .env .env.local .env.example
git diff --check
git diff --cached --check
```

## Contribution workflow

1. Start a focused branch, for example `git switch -c docs/clarify-case-history`. Keep changes within the approved phase.
2. Update affected module notes, the [tracker](PROJECT_PROGRESS.md) and any relevant [decision records](docs/architecture/decision-records.md).
3. Stage named paths. Inspect `git diff --cached` and run the applicable checks. Follow the [review checklist](docs/development/review-checklist.md).
4. Commit one coherent change. Use `type(scope): imperative summary`, with scope optional. Examples include `docs: clarify evidence provenance` and `chore(repo): exclude local experiment runs`. Use `feat`, `fix`, `test` or `refactor` where appropriate.
5. Push the topic branch with `git push -u origin HEAD`. Compare `git rev-parse HEAD` with the matching remote branch from `git ls-remote origin refs/heads/docs/clarify-case-history`, substituting your branch name.
6. Open a pull request into `development` with the scope, checks performed, limitations and review questions. Resolve review comments before merging. Promote to `main` only after milestone review.
