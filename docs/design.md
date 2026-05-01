# Painting Job Work — Design Notes

Living document. Captures decisions; do not treat as a spec.

## Business flow

1. **Enquiry** — customer reaches out asking for a painting quote (qty, type of item, color, finish).
2. **Proposal** — we send Quotation with: min qty, rate per qty, validity, T&Cs / assumptions.
3. **Negotiation** — customer either accepts or asks for revision; revised Quotation issued.
4. **Award** — customer issues PO → we create Sales Order.
5. **Material receipt** — customer ships raw items via DC. We log them as customer-provided material received into a customer-owned warehouse. **No purchase, no valuation impact on us.**
6. **Painting** — multi-stage operations: primer → base coat → topcoat (per Job Card).
7. **Delivery** — painted items shipped back to customer (Delivery Note).
8. **Invoicing** — Sales Invoice for the painting service only (rate × qty).

## Mapped to ERPNext

| Flow step | ERPNext object | Notes |
|---|---|---|
| Enquiry | Opportunity | optional, can skip and start from Quotation |
| Proposal | Quotation | service item: "Painting — <spec>" |
| Revision | Quotation amendment | |
| Customer PO | Sales Order | source = Quotation |
| Material in (DC) | Subcontracting Inward Order + Stock Entry "Receive from Customer" | item must have `is_customer_provided_item=1`; lands in customer-linked Warehouse (`Warehouse.customer`) |
| Painting | 3 Job Cards per Work Order (one per stage) — see below | |
| Material out | Delivery Note (NOT Subcontracting Delivery SE) | DN required for Indian e-way bill compliance |
| Bill | Sales Invoice from Sales Order | service line only; zero-value DN, value carried by SI |

## Decisions made

- **Job Card structure** — *one Job Card per painting stage*. BOM has 3 Operations (Paint - Primer / Base / Topcoat), each on the "Paint Booth" workstation. ERPNext auto-creates 3 Job Cards per Work Order. Stage gating enforced server-side: Base/Topcoat blocked until previous stage is `Completed` and `dry_until` has passed.
- **Customer warehouse model** — *one warehouse per customer*. SCIO validation requires `Warehouse.customer == scio.customer`, so the model is forced. demo_setup auto-creates `<Customer> Stock` per customer.
- **Paint consumption tracking** — *yes*. Each painting stage's Job Card carries `paint_item`, `paint_warehouse`, `paint_qty`. On stage completion, a Material Issue Stock Entry is auto-created consuming paint_qty from paint_warehouse. Paint stock seeded by demo at `Paint Stock - SVE` warehouse.
- **DN replacing Subcontracting Delivery SE** — Indian e-way bill compliance requires a Delivery Note for every physical material movement. Custom Field `Delivery Note.subcontracting_inward_order` + per-row `scio_detail` link the DN back to the SCIO so per-item `delivered_qty` updates on submit/cancel.
- **Create SCIO button = upstream ERPNext button + painting defaults** — the "Create → Subcontracting Inward Order" button on a submitted, `is_subcontracted=1` Sales Order is what ops use. A `before_insert` hook (`overrides/scio.py`) auto-fills `customer_warehouse` (first Warehouse linked to `Customer`), `set_delivery_warehouse` (site's Finished Goods), and each item's `delivery_warehouse` — so the draft arrives already review-ready.

## Open design questions

- **Quotation revisioning** — use Frappe's built-in amend flow or a custom "Revision No." field?
- **Stage drying** — `dry_time_hours` defaulted to 4 on Operation master; demo overrides to 0 for fast testing. Is per-customer / per-color override needed?

## What this app must add (the real scope)

Everything the customer flow needs that ERPNext doesn't ship out of the box. Status tracked next to each item.

| # | Item | Status |
|---|---|---|
| 1 | Item-level paint specs (color, finish, primer required, dry time) — Custom Field on Item | **Done** (Custom Fields + Item-spec override in Job Card `_apply_stage_defaults`) |
| 2 | Quotation template for painting — pre-populated T&Cs, min-qty enforcement | **Done** (`Painting Settings` single doctype with `enforce_min_qty` toggle + default T&Cs; Quotation `before_insert`/`validate` hooks) |
| 3 | Proposal PDF print format | **Done** (`Painting Proposal` print format on Quotation) |
| 4 | Job Card print format with paint specs | **Done** (`Painting Job Card` print format) |
| 5 | Delivery Note with before/after photos field | **Done** (`before_photo` / `after_photo` Custom Fields) |
| 6 | Customer-owned stock report (drill-down) | **Done** (`Customer Owned Stock` script report) |
| 7 | Job aging by stage report | **Done** (`Job Aging By Stage` script report) |
| 8 | Paint consumption by SKU report | **Done** (`Paint Consumption By SKU` script report) |
| 9 | Quotation → SO → SCIO automation | **Done** (upstream SO "Create SCIO" button + `before_insert` hook fills painting defaults) |
| 10 | Notifications (proposal sent/approved, material received, ready, invoiced) | **Done** (5 Notification fixtures, all Submit-event Email) |
| 11 | DN ↔ SCIO link so DN updates `delivered_qty` (e-way bill flow) | **Done** (Custom Fields + doc_events) |
| 12 | Multi-stage Job Card with dry-time gating + paint consumption | **Done** (Operation master config + Job Card overrides) |

## Demo / dev driver

`painting_job_work/demo_setup.py` is the central scripted driver. All steps are idempotent.

| Function | What it does |
|---|---|
| `create_demo_data` | Seeds Customer, Items (chair raw, painted FG, service), paint items (Primer/Base/Topcoat), Paint Stock warehouse, Workstation, 3 Operations with stage config, BOM with 3 painting operations, Subcontracting BOM, paint-stock material receipt |
| `create_demo_transactions` | Creates Quotation → Sales Order → draft SCIO (linked; painting defaults auto-filled by `before_insert` hook) |
| `run_receive_from_customer(scio, qty=None)` | Submits a "Receive from Customer" Stock Entry on the SCIO. `qty` caps per-RM-line receipt for partial-receive scenarios (TC-02) |
| `run_return_raw_material(scio, qty=None)` | Submits a "Return Raw Material to Customer" Stock Entry (TC-03) returning unused received stock from the customer warehouse |
| `run_manufacture` | Submits Work Order from SCIO; commits early so auto-created Job Cards persist; gates Manufacture SE on all painting stages being Completed |
| `run_painting_stages` | Walks all 3 painting Job Cards in order, sets `paint_qty` + `dry_time_hours=0`, completes each — auto-triggers paint consumption Stock Entry per stage |
| `run_delivery_and_invoice` | Cancels any Subcontracting Delivery SE on the SCIO; releases Stock Reservation; creates DN (e-way bill) + Sales Invoice |
| `reset_delivery_and_invoice` | Cancels DN + SI so the delivery cycle can be re-run |

Typical end-to-end run on a fresh site:
```
bench --site painting.localhost execute painting_job_work.demo_setup.create_demo_data
bench --site painting.localhost execute painting_job_work.demo_setup.create_demo_transactions
# Submit the SCIO in the UI, then:
bench --site painting.localhost execute painting_job_work.demo_setup.run_receive_from_customer
bench --site painting.localhost execute painting_job_work.demo_setup.run_manufacture       # creates WO + 3 JCs
bench --site painting.localhost execute painting_job_work.demo_setup.run_painting_stages   # completes all 3 stages, consumes paint
bench --site painting.localhost execute painting_job_work.demo_setup.run_manufacture       # now runs the Manufacture SE
bench --site painting.localhost execute painting_job_work.demo_setup.run_delivery_and_invoice
```

### Edge-case scenarios

- **TC-02 (partial receive)** — customer ships 6/10 chairs first. Run `run_receive_from_customer(qty=6)`, then later `run_receive_from_customer(qty=4)`. SCIO `received_qty` accumulates across both SEs.
- **TC-03 (return raw material)** — customer over-shipped or cancelled. After a receipt but before Manufacture, call `run_return_raw_material(qty=N)` to ship unused raw stock back out of the customer warehouse. Returned qty is deducted from what's available for Work Orders.

## Out of scope (for v1)

- Per-item serial tracking (batch-level only).
- Multi-currency invoicing (assume INR).
- Online customer portal for proposal approval.
- Paint mixing / formula management.
