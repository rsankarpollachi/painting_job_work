# Painting Job Work

A Frappe custom app for businesses that perform painting as a job-work service on customer-owned items (e.g. chairs, furniture, parts).

Installs alongside [ERPNext](https://github.com/frappe/erpnext) v16+ and extends ERPNext's built-in **Inward Subcontracting** feature with painting-specific data, workflows, and reports.

## Status

Early scaffolding. See `docs/design.md` for the planned feature set and `CLAUDE.md` for working notes.

## Naming

- **Repo / directory**: `painting-job-work` (hyphenated)
- **Frappe app / Python package**: `painting_job_work` (snake_case — Python module names cannot contain hyphens)

The hyphenated repo name is what you `git clone` and what `bench get-app` points at; the underscored name is what shows up inside the bench's `apps/` and in `bench install-app painting_job_work`.

## Install (once scaffolded)

```bash
# In your bench root
bench get-app /Users/rsankarpollachi/git/EPRNext-dev/painting-job-work
bench --site <your-site> install-app painting_job_work
```

## License

TBD.
