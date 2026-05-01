# Installing `painting_job_work` on a fresh ERPNext site

Verified end-to-end on a clean `painting-fresh.localhost` site (frappe 16.15.0,
erpnext 16.14.0). Every step below is non-interactive — copy and run.

## Prerequisites

- Frappe **bench** already initialized (`bench init frappe-bench --frappe-branch version-16`).
- ERPNext app already in the bench's `apps/` (`bench get-app erpnext --branch version-16`).
- This app on disk and registered with the bench. Either:
  - Symlink the repo into `apps/`: `ln -s /path/to/painting-job-work ~/frappe-bench/apps/painting_job_work`
  - Or `bench get-app painting_job_work <git-url>`.
- MariaDB reachable; `common_site_config.json` already has `mariadb_root_*` set (bench's defaults are fine).

## 1. Create the site

```bash
cd ~/frappe-bench
bench new-site painting-fresh.localhost \
  --db-name painting_fresh \
  --admin-password admin \
  --mariadb-user-host-login-scope='%' \
  --install-app erpnext
```

Optional — pin the site to its own webserver port (purely for site-config
documentation; bench itself routes by `Host` header on the shared port):

```bash
bench --site painting-fresh.localhost set-config webserver_port 8001
```

## 2. Run the ERPNext setup wizard (creates Company)

The painting demo driver requires a Company to exist. ERPNext doesn't auto-run
the wizard on `install-app`, so run it programmatically:

```bash
bench --site painting-fresh.localhost console <<'PY'
from frappe.desk.page.setup_wizard.setup_wizard import setup_complete
import frappe
setup_complete({
    "language": "English", "country": "India", "timezone": "Asia/Kolkata",
    "currency": "INR",
    "full_name": "Administrator", "email": "admin@example.com", "password": "admin",
    "company_name": "Sri Vari Engineering", "company_abbr": "SVE",
    "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31",
    "chart_of_accounts": "Standard", "domains": ["Manufacturing"],
})
frappe.db.commit()
PY
```

Substitute your own company name, abbr, and FY dates as needed. The driver
reads whichever Company is the `Global Defaults.default_company`.

## 3. Install `painting_job_work`

```bash
bench --site painting-fresh.localhost install-app painting_job_work
```

This applies five idempotent post-model-sync patches that install all Custom
Fields (Item paint specs, DN photos, SCIO autofill, min-qty), and ships the
fixtures listed in `hooks.py`:

- 11 painting-related Custom Fields across Item, Delivery Note, Job Card, Operation, etc.
- 3 script reports (`Customer Owned Stock`, `Job Aging By Stage`, `Paint Consumption By SKU`)
- 5 workflow Notifications (proposal sent/approved, material received, ready for dispatch, invoiced)
- 2 Print Formats (`Painting Proposal`, `Painting Job Card`)
- `Painting Settings` Single doctype (with `enforce_min_qty=1` default)

## 4. Verify the install

```bash
bench --site painting-fresh.localhost console <<'PY'
import frappe
print("Painting Custom Fields:", len(frappe.get_all("Custom Field", filters={"name": ["like", "%painting%"]})))
print("Reports:", frappe.get_all("Report", filters={"name": ["in", ["Customer Owned Stock", "Job Aging By Stage", "Paint Consumption By SKU"]]}, pluck="name"))
print("Notifications:", frappe.get_all("Notification", filters={"name": ["like", "Painting%"]}, pluck="name"))
print("Print Formats:", frappe.get_all("Print Format", filters={"name": ["like", "Painting%"]}, pluck="name"))
print("Painting Settings.enforce_min_qty:", frappe.db.get_single_value("Painting Settings", "enforce_min_qty"))
PY
```

Expected: 11 Custom Fields, 3 Reports, 5 Notifications, 2 Print Formats,
`enforce_min_qty: 1`.

## 5. Seed demo masters and run the e2e flow

```bash
bench --site painting-fresh.localhost execute painting_job_work.demo_setup.create_demo_data
bench --site painting-fresh.localhost execute painting_job_work.tests.e2e_blue_oak.run
bench --site painting-fresh.localhost execute painting_job_work.tests.min_qty_smoke.run
```

Expected: e2e prints 11 PASS rows and a `RESULTS_JSON_END` block; min-qty
smoke prints 4 PASS rows.

## What this app does NOT install

- A Company. Use the setup wizard (step 2).
- Customers, Items, Warehouses, BOMs, paint inventory. Run
  `painting_job_work.demo_setup.create_demo_data` for a quick demo, or seed
  your own through the desk UI.
- Email server settings for the workflow notifications. Configure
  `Email Account` (outgoing) before the Submit-event notifications can
  actually deliver.

## Uninstall

```bash
bench --site painting-fresh.localhost uninstall-app painting_job_work
```

This removes the `Painting Settings` doctype and the fixtures owned by the
app. The Custom Fields installed by the patches are owned by the app's
fixture filters and are removed alongside the uninstall.
