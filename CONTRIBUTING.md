# Contributing

- Keep `main` protected and merge changes through pull requests; do not push
  directly to `main`.
- Create task branches from `main` using `feature/<name>-<task>` (lowercase,
  hyphen-separated), for example `feature/sofia-ingestion`.
- Keep pull requests focused and small. Ask a teammate to review before merging
  and describe any schema or configuration changes.
- Do not commit credentials, `.env` files, or generated data. Use `.env.example`
  as the template for local settings.

Repository administrators must enable the `main` branch protection rule in
GitHub settings and add team members as collaborators.
