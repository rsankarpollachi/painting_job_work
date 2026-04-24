# Job-Work Custom App — Specification Template

This is a **reusable blueprint** extracted from `painting_job_work`. It describes every
design decision and extension point so the same pattern can be forked for any other
job-work business on ERPNext v16 (CNC machining, powder-coating, heat-treatment,
plating, laser-cutting, etc.).

The app is a **Frappe custom app**, never an ERPNext fork. Every painting-specific
choice below is tagged with `[CUSTOMIZE]` — those are the knobs you turn for your
trade. Everything else is shared plumbing you can keep as-is.

---

## 1. Business shape this template assumes

The template fits any shop that:

- Receives **customer-owned material** (no purchase, zero valuation on your books)
- Runs it through a **multi-stage process** (paint coats / CNC ops / heat-treat cycles)
- Ships the **transformed part back** to the same customer
- **Bills a service fee only** — never the finished good

If that's your flow, ERPNext's **Inward Subcontracting** already covers 80% of it.
This template fills the remaining 20% (industry defaults, wizards, reports, notifications).

### `[CUSTOMIZE]` — your domain in one paragraph

> Rewrite the one-paragraph domain so every future reader understands the trade.
>
> **Painting example (from painting_job_work):** Customer ships raw items →
> primer → base → topcoat → ships back → invoice for service only.
>
> **CNC example (to draft):** Customer ships raw billet / casting / extrusion →
> turning → milling → drilling/tapping → deburring → inspection → ships back →
> invoice for machining service only. Tracked per job by drawing revision;
> consumables = tooling inserts + coolant (not billed separately unless scoped).

---

## 2. Mapping to ERPNext doctypes (don't reinvent)

Keep this table 1:1 for any job-work trade. The mapping doesn't change; only the
item/BOM content does.

| Business step | ERPNext doctype |
|---|---|
| Customer enquiry | Opportunity |
| Proposal (rate / min qty / validity / T&Cs) | Quotation (service item line) |
| Customer awards PO | Sales Order |
| Customer ships raw material via DC | Subcontracting Inward Order + "Receive from Customer" Stock Entry |
| Multi-stage processing | Work Order → Job Card (one op per stage) |
| Ship processed part back | "Subcontracting Delivery" Stock Entry + Delivery Note |
| Bill service | Sales Invoice |

**Indian e-way bill note:** every physical stock movement requires a Delivery Note
alongside. Don't collapse the DC + DN into a single Stock Entry. This applies to
*every* Indian trade, not just painting.

---

## 3. Core upstream features to lean on (don't duplicate)

- `Subcontracting Inward Order` doctype
- `SubcontractingInwardController` — handles Receive / Manufacture / Deliver / Return
- `is_customer_provided_item=1` on Item — marks customer-owned material as zero-valuation
- `is_sub_contracted_item=1` on FG Item — makes it schedulable through Work Order
- `Job Card` with multiple operations — your per-stage tracking unit

If you're tempted to write a new doctype for any of these, stop and read the
upstream source first (`/Users/rsankarpollachi/git/EPRNext-dev/erpnext-16.14.0/`).

---

## 4. What this template adds on top of ERPNext

Listed in layers — each section is independent, so you can drop any layer you don't need.

### 4.1 Custom Fields on stock Item `[CUSTOMIZE heavily]`

Fields injected onto `Item` (via fixtures, so they install on every site):

**Painting fields (to replace for CNC):**
- `paint_color`, `paint_finish`, `requires_primer`, `coats_required`,
  `paint_qty_per_unit`, `dry_time_hours_per_coat`, `min_painting_qty`

**CNC replacement (draft):**
- `drawing_number`, `drawing_revision`, `material_grade`, `tolerance_class`
  (IT6/IT7/IT8), `surface_finish_ra`, `heat_treatment_required`,
  `cycle_time_minutes_per_piece`, `first_article_inspection_required`,
  `min_machining_qty`

Keep `min_<trade>_qty` — it's generic-useful; quotation logic below reuses it.

### 4.2 Custom Fields on Operation `[CUSTOMIZE]`

Each op carries trade-specific metadata. For painting: `painting_stage`,
`default_paint_item`, `dry_time_hours`. For CNC: `machining_stage`
(Turning/Milling/Drilling/Tapping/Deburring/Inspection), `default_tool_item`,
`machine_cycle_time_minutes`, `setup_time_minutes`.

### 4.3 Custom Field on Painting Settings / `<Trade> Settings` (Singleton)

Site-wide defaults, overridable per customer. Keep:
- `min_<trade>_qty` (site default)
- `default_workstation`
- `default_finish` / `default_tolerance_class`
- `default_terms` (Link → Terms and Conditions)

### 4.4 Quotation hook — min-qty enforcement

`doc_events` on Quotation validate: for each row whose item is an FG of this trade,
if qty < `min_<trade>_qty` (customer override → site default), throw.

Works identically for any trade. Just rename the fields.

### 4.5 Workflow Notifications

Email/system notifications on state transitions. The template ships these —
rename subjects/bodies for your trade:

- New Quotation draft assigned
- Quotation validity expiring
- Sales Order awarded (notify ops)
- Inward Order received (notify shop floor)
- Job Card stage complete
- Delivery Note issued to customer

### 4.6 Reports

- `Customer Owned Stock` — what customer material is currently with us (generic, keep)
- `Job Aging By Stage` — rename stages to your process (for painting: Primer/Base/Topcoat; for CNC: Turning/Milling/Drilling/Deburring/Inspection)
- `<Consumable> Consumption By SKU` — for painting: paint liters per FG; for CNC: tool-tip-life per FG or coolant liters

### 4.7 Print Formats

- Job Card print — show stage, operator, start/end, QC photo/measurement
- Delivery Note "Subcontracting Delivery" variant

### 4.8 Workspace + landing page

- **Desk Workspace** (`<Trade> Workflow`): shortcuts + stage cards + reports + wizards
- **Mermaid flow page** (`/<trade>-flow`): single-page diagram with clickable nodes that open lists in new tabs. Keep the node graph; only rename labels.

### 4.9 Onboarding Wizards (one-form, submit = create everything, cancel = revert all)

Two submittable DocTypes that bundle repetitive master-creation. **Keep both —
they are trade-agnostic.** Only the Product Setup wizard needs field renames.

**`<Trade> Customer Onboarding`** (autoname `<ABBR>-.YYYY.-.####`, e.g. `PCO-`, `CCO-`):
- Inputs: customer identity, primary contact, primary address, trade defaults
- On submit: creates Customer + customer-owned Warehouse + Contact + Address in one txn
- On cancel: deletes all four in reverse dependency order; status = `Reverted`

**`<Trade> Product Setup`** (autoname `<ABBR>-.YYYY.-.####`, e.g. `PPS-`, `CPS-`):
- Inputs: product label, customer, service rate, min qty, item codes (raw/FG/service), stage consumables, process spec
- On submit: creates 3 Items + BOM (with one operation per stage + consumable rows) + Subcontracting BOM
- On cancel: deletes Subcontracting BOM → BOM → Service Item → FG Item → Raw Item (reverse dep order); status = `Reverted`

**Raw Item gotcha (common to every trade):** always set `is_purchase_item=0`
and `is_sales_item=0` alongside `is_customer_provided_item=1`, otherwise ERPNext
throws `"Customer Provided Item" cannot be Purchase Item also`.

**Customer Group / Territory gotcha:** default "All Customer Groups" is a *group*
node in ERPNext and cannot be assigned to a Customer. Use a helper that picks the
first leaf (`is_group=0`) node or the user's preference:

```python
def _leaf(doctype, preferred):
    if preferred and frappe.db.get_value(doctype, preferred, "is_group") == 0:
        return preferred
    leaf = frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="lft")
    if not leaf:
        frappe.throw(_("No non-group {0} exists. Create one first.").format(doctype))
    return leaf
```

---

## 5. Trade-specific parameters — a single table to rewrite

Fork `painting_job_work` → rename everything below and you're 80% done.

| Parameter | Painting value | CNC machining value `[CUSTOMIZE]` |
|---|---|---|
| App name (hyphenated) | `painting-job-work` | `cnc-job-work` |
| Python package | `painting_job_work` | `cnc_job_work` |
| Module label | `Painting Job Work` | `CNC Job Work` |
| Workspace title | `Painting Workflow` | `CNC Workflow` |
| Landing URL | `/painting-flow` | `/cnc-flow` |
| Onboarding DocType | `Painting Customer Onboarding` | `CNC Customer Onboarding` |
| Onboarding autoname | `PCO-.YYYY.-.####` | `CCO-.YYYY.-.####` |
| Product Setup DocType | `Painting Product Setup` | `CNC Product Setup` |
| Product Setup autoname | `PPS-.YYYY.-.####` | `CPS-.YYYY.-.####` |
| Settings singleton | `Painting Settings` | `CNC Settings` |
| Min-qty field name | `min_painting_qty` | `min_machining_qty` |
| Stages | Primer / Base / Topcoat | Turning / Milling / Drilling / Tapping / Deburring / Inspection |
| Stage operation names | `Paint - Primer`, `Paint - Base`, `Paint - Topcoat` | `CNC - Turning`, `CNC - Milling`, `CNC - Drilling`, `CNC - Tapping`, `CNC - Deburring`, `CNC - Inspection` |
| Default workstation | `Paint Booth` | `CNC Mill` / `CNC Lathe` / `VMC-1` |
| Consumable concept | paint liters per coat | tool life (minutes) per piece, coolant liters |
| Consumable UOM | Litre | Nos (inserts) / Litre (coolant) / Hours (tool life) |
| Quality attributes | color, finish, coats | tolerance class, surface Ra, material grade |
| FG item name suffix | `(painted)` | `(machined)` |
| Raw item code suffix | `-RAW` | `-STOCK` or `-BLANK` |
| Service item code suffix | `-PAINT-SVC` | `-MACH-SVC` |

---

## 6. Stage model — the one place painting and CNC actually differ in structure

**Painting stages are homogeneous**: each stage is "apply consumable × coats".
Data model collapses to `(stage, operation, paint_item)` with a shared
`paint_qty_per_unit`.

**CNC stages are heterogeneous**: turning consumes inserts + time on a lathe;
drilling consumes drill bits + time on a mill; deburring is manual. Each op has
its own consumable, its own workstation, its own cycle time. Model as:

```
Stage child table on CNC Product Setup:
  - stage_name (Data)           # e.g. "Turning OP-10"
  - operation (Link Operation)
  - workstation (Link Workstation)
  - cycle_time_minutes (Float)
  - setup_time_minutes (Float)
  - tool_item (Link Item, optional)
  - tool_life_pieces (Int)      # how many parts per tool
```

Then the Product Setup wizard iterates this child table when building the BOM
instead of painting's hard-coded `STAGE_OPERATIONS = [("Primer",...), ("Base",...), ("Topcoat",...)]`.

This is the most important structural deviation from the painting template —
everything else is rename.

---

## 7. Tests & verification pattern (keep verbatim)

Each trade ships a smoke test that:

1. Inserts a wizard doc → submits → asserts status=`Completed` and all downstream records exist
2. Cancels the wizard → asserts status=`Reverted` and all downstream records are gone
3. Exits non-zero on any FAIL so CI catches regressions

Run as: `bench --site <site> execute <app>.tests.wizard_smoke.run`

Keep this harness — it's the single highest-signal test for the whole app.

---

## 8. Install contract (must remain distributable)

The app **must install cleanly on any fresh ERPNext v16 site**. The install path
verified on `painting-fresh.localhost` and documented in `INSTALL.md`:

1. `bench new-site <name> --install-app erpnext`
2. Run ERPNext setup wizard programmatically (`setup_complete()` call) —
   needed because `create_demo_data` requires a Company before install-app runs
3. `bench install-app <your_app>`
4. Verify fixtures: Custom Fields, Workspace, Notifications, Reports all present
5. Run smoke test + e2e script
6. Open landing page at `http://<site>:8000/<trade>-flow`

Don't hardcode anything that depends on the dev site — no hardcoded Company,
Warehouse, Item. Fetch defaults via `frappe.defaults.get_user_default("Company")`
or `frappe.db.get_single_value("Global Defaults", "default_company")` and throw
a helpful error if missing.

---

## 9. What NOT to do (mistakes we already made and fixed)

- **Don't use autoname format `"format:PCO-.YYYY.-.####"`.** The `format:` prefix
  requires `{YYYY}` syntax. The dot-prefix (`.YYYY.`) works *only without* the
  `format:` prefix. Correct: `"PCO-.YYYY.-.####"`.
- **Don't hardcode Customer Group = "All Customer Groups"** or Territory = "All
  Territories". Both are group nodes and reject assignment.
- **Don't set `is_customer_provided_item=1` without also setting
  `is_purchase_item=0`.** ERPNext throws a validation error.
- **Don't modify ERPNext source** even if it would be a one-line fix. Every such
  change has to be re-applied on every upgrade and every install — use hooks.
- **Don't collapse DC + DN into one document** for Indian e-way bill compliance.
- **Don't open landing-page links in the same tab.** Use `_blank` on the
  Mermaid click directive and a JS post-render fallback on the SVG anchors.

---

## 10. Suggested fork procedure for the CNC app

1. `cp -r painting-job-work cnc-job-work` (outside of bench)
2. Global rename (respect case): `painting_job_work` → `cnc_job_work`,
   `Painting Job Work` → `CNC Job Work`, `Painting` → `CNC`/`Machining` per section 5 table, `painting-flow` → `cnc-flow`, `PCO` → `CCO`, `PPS` → `CPS`
3. In `hooks.py` → rename `app_name`, `app_title`, fixture filters
4. Replace the `STAGE_OPERATIONS` constant in product-setup with a child-table
   driven loop (section 6)
5. Rewrite Custom Field definitions in fixtures — swap paint attributes for
   machining attributes
6. Rewrite `www/<trade>-flow.html` — Mermaid nodes keep the same workflow topology; only labels change
7. Rewrite wizard JS auto-suggest slug suffixes (`-RAW` → `-STOCK`, etc.)
8. Update smoke test sample data to CNC items
9. `bench new-site cnc.localhost --install-app erpnext` → install-app cnc_job_work → smoke-test → iterate
10. Keep painting-job-work and cnc-job-work as **sibling custom apps** in the
    same bench. A shop that does both can install both; mass of fixtures won't
    collide because the DocType names are distinct.
