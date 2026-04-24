# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A Frappe **custom app** named `painting_job_work` that layers painting-job-work specific data and workflows on top of ERPNext v16's built-in Inward Subcontracting feature.

The reference ERPNext source code lives at `/Users/rsankarpollachi/git/EPRNext-dev/erpnext-16.14.0/` (separate repo). **Never modify that source** — this app must remain installable on any standard ERPNext v16 site.

## Why a custom app, not an ERPNext fork

The user runs a job-work painting business and wants the app distributable to other sites later. Any change to upstream ERPNext would have to be re-applied on every install and tracked through ERPNext upgrades.

## Domain (one-paragraph context)

User paints customer-owned items (chairs etc.). Customer ships raw items via DC → user receives, paints in stages (primer → base → topcoat) → ships back → invoices for the painting service only. **The painted items are never owned by the user; no Purchase Receipt or Purchase Invoice is created at any point.**

## How the flow maps to ERPNext objects

| Step | ERPNext doctype |
|---|---|
| Customer enquiry | Opportunity |
| Proposal (with min qty, rate, validity, T&Cs) | Quotation (service item) |
| Customer awards PO | Sales Order |
| Customer ships raw item via DC | Subcontracting Inward Order + "Receive from Customer" Stock Entry |
| Multi-stage painting | Job Card / operations on a Manufacture Stock Entry |
| Ship painted item back | "Subcontracting Delivery" Stock Entry → Delivery Note |
| Bill painting service | Sales Invoice |

## Upstream features we lean on (do not duplicate)

ERPNext v16 already provides:
- `Subcontracting Inward Order` doctype (`erpnext/subcontracting/doctype/subcontracting_inward_order/`)
- `SubcontractingInwardController` (`erpnext/controllers/subcontracting_inward_controller.py`) — handles "Receive from Customer", "Manufacture", "Subcontracting Delivery", "Return Raw Material to Customer"
- `is_customer_provided_item` flag on Item — the standard way to mark customer-owned material so it has zero valuation and is not treated as a purchase

This app extends those — it does not replace them.

## Design decisions captured so far

- **Tracking granularity**: batch-level for now (no per-item serial numbers). Revisit if customers later demand per-piece traceability.
- **Painting stages**: multi-stage (primer → base → topcoat) modeled as separate operations on a Job Card / Routing, so each stage can be tracked, timed, and quality-checked independently.
- **No upstream modification**: all extension via Frappe's customization hooks (Custom Fields, doctype overrides via hooks, server scripts, custom doctypes).

## Repo layout (as scaffolded by `bench new-app`)

```
painting-job-work/                  # repo root (hyphenated)
    painting_job_work/              # Python package (snake_case)
        hooks.py                    # registers all extensions
        modules.txt                 # lists modules (currently: "Painting Job Work")
        patches.txt                 # migration patches registry
        painting_job_work/          # module folder → doctype/ etc. go here
        public/                     # static assets (JS/CSS bundles)
        templates/                  # Jinja templates / www pages
        config/                     # desktop/workspace config
        patches/                    # migration patch scripts
    pyproject.toml                  # app metadata + ruff config
    .pre-commit-config.yaml
    CLAUDE.md, README.md, docs/
```

## Landing page + onboarding wizards

- **Workspace**: `Painting Workflow` (desk URL `/app/painting-workflow`) — single-page dashboard with shortcuts to the Mermaid diagram, New Quotation, Onboard Customer, Setup Product, and cards for every stage/report.
- **Mermaid flow page**: `/painting-flow` (www template at `painting_job_work/www/painting-flow.{py,html}`). All node clicks open in a new tab via `_blank` on the mermaid click directive + a post-render JS fallback that forces `target="_blank"` on the rendered SVG anchors.
- **Painting Customer Onboarding** (`PCO-.YYYY.-.####`, submittable): one form → Customer + customer-owned Warehouse + primary Address + primary Contact. `on_cancel` reverts by deleting all four in reverse dependency order and sets status `Reverted`.
- **Painting Product Setup** (`PPS-.YYYY.-.####`, submittable): one form → Raw Item (`is_customer_provided_item=1`, `is_purchase_item=0`), FG Item (`is_sub_contracted_item=1` with paint-spec custom fields), Service Item, BOM with 3 painting operations + paint consumption rows, Subcontracting BOM. `on_cancel` deletes all downstream records.
- **Revert in UI**: open the submitted wizard record → Menu → Cancel. Fails loudly if a downstream record is already linked to a Sales Order / Work Order (expected — revert is for undoing a mistake, not tearing down active records).
- **Smoke test**: `bench --site <site> execute painting_job_work.tests.wizard_smoke.run` — inserts, submits, reverts both wizards and checks downstream records.

## Local environment (already set up)

- **Bench**: `~/frappe-bench/` (pre-existing, bench 5.29.1)
- **Sites**: `painting.localhost` (original, with demo data) and `painting-fresh.localhost` (fresh install, used to verify the app is distributable). Admin password on both: `admin`.
- **Other site**: `erpnext.localhost` — user's separate experiment, do not touch
- **Bench registers this app via a symlink**: `~/frappe-bench/apps/painting_job_work` → `/Users/rsankarpollachi/git/EPRNext-dev/painting-job-work`. Code lives in git; bench sees it transparently.
- **Installed on both painting sites**: frappe 16.15.0, erpnext 16.14.0, painting_job_work 0.0.1
- **Bench routes by Host header on shared gunicorn port 8000** — the per-site `webserver_port` in `site_config.json` is informational only.

## Commands

All bench commands run from `~/frappe-bench/`, not from this repo.

```bash
# Start all services (web, worker, scheduler, etc.) — leave running in a terminal
bench start

# Browse the app
open http://painting.localhost:8000
# Login: Administrator / admin

# Re-install on this site (destructive — wipes site data for this app)
bench --site painting.localhost reinstall

# Run this app's tests
bench --site painting.localhost run-tests --app painting_job_work

# Apply schema changes after editing a doctype .json
bench --site painting.localhost migrate

# Export customizations (Custom Fields, Property Setters, Client Scripts) as fixtures
bench --site painting.localhost export-fixtures --app painting_job_work
```

## Working notes for Claude

- Before adding a custom doctype, check whether a Custom Field on an existing ERPNext doctype solves the problem — the upgrade path is much smoother.
- When extending an ERPNext controller, prefer `doc_events` / `override_doctype_class` hooks over monkey-patching.
- Keep all customizations exportable as **fixtures** so they apply on fresh installs at other sites.
