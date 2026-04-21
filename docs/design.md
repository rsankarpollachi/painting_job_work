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

## Open design questions

- **Quotation revisioning** — use Frappe's built-in amend flow or a custom "Revision No." field?
- **Stage drying** — `dry_time_hours` defaulted to 4 on Operation master; demo overrides to 0 for fast testing. Is per-customer / per-color override needed?

## What this app must add (the real scope)

Everything the customer flow needs that ERPNext doesn't ship out of the box. Status tracked next to each item.

| # | Item | Status |
|---|---|---|
| 1 | Item-level paint specs (color, finish, primer required, dry time) — Custom Field on Item | TODO |
| 2 | Quotation template for painting — pre-populated T&Cs, min-qty enforcement | TODO |
| 3 | Proposal PDF print format | TODO |
| 4 | Job Card print format with paint specs | TODO |
| 5 | Delivery Note with before/after photos field | TODO |
| 6 | Customer-owned stock report (drill-down) | **Done** (`Customer Owned Stock` script report) |
| 7 | Job aging by stage report | TODO |
| 8 | Paint consumption by SKU report | TODO |
| 9 | Quotation → SCIO automation | TODO |
| 10 | Notifications (proposal sent/approved, material received, ready, invoiced) | TODO |
| 11 | DN ↔ SCIO link so DN updates `delivered_qty` (e-way bill flow) | **Done** (Custom Fields + doc_events) |
| 12 | Multi-stage Job Card with dry-time gating + paint consumption | **Done** (Operation master config + Job Card overrides) |

## Demo / dev driver

`painting_job_work/demo_setup.py` is the central scripted driver. All steps are idempotent.

| Function | What it does |
|---|---|
| `create_demo_data` | Seeds Customer, Items (chair raw, painted FG, service), paint items (Primer/Base/Topcoat), Paint Stock warehouse, Workstation, 3 Operations with stage config, BOM with 3 painting operations, Subcontracting BOM, paint-stock material receipt |
| `create_demo_transactions` | Creates Quotation → Sales Order → draft SCIO (linked) |
| `run_manufacture` | Submits Work Order from SCIO; commits early so auto-created Job Cards persist; gates Manufacture SE on all painting stages being Completed |
| `run_painting_stages` | Walks all 3 painting Job Cards in order, sets `paint_qty` + `dry_time_hours=0`, completes each — auto-triggers paint consumption Stock Entry per stage |
| `run_delivery_and_invoice` | Cancels any Subcontracting Delivery SE on the SCIO; releases Stock Reservation; creates DN (e-way bill) + Sales Invoice |
| `reset_delivery_and_invoice` | Cancels DN + SI so the delivery cycle can be re-run |

Typical end-to-end run on a fresh site:
```
bench --site painting.localhost execute painting_job_work.demo_setup.create_demo_data
bench --site painting.localhost execute painting_job_work.demo_setup.create_demo_transactions
# Receive from Customer happens in the SCIO UI (programmatic alternative TBD)
bench --site painting.localhost execute painting_job_work.demo_setup.run_manufacture       # creates WO + 3 JCs
bench --site painting.localhost execute painting_job_work.demo_setup.run_painting_stages   # completes all 3 stages, consumes paint
bench --site painting.localhost execute painting_job_work.demo_setup.run_manufacture       # now runs the Manufacture SE
bench --site painting.localhost execute painting_job_work.demo_setup.run_delivery_and_invoice
```

## Out of scope (for v1)

- Per-item serial tracking (batch-level only).
- Multi-currency invoicing (assume INR).
- Online customer portal for proposal approval.
- Paint mixing / formula management.
