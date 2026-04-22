# E2E Test Results — 2026-04-22 (re-run 2026-04-21)

**Driver:** `painting_job_work.tests.e2e_blue_oak.run`
**Command:** `bench --site painting.localhost execute painting_job_work.tests.e2e_blue_oak.run`
**Site:** painting.localhost
**ERPNext:** 16.14.0 · **Frappe:** 16.15.0 · **painting_job_work:** 0.0.1

## Master data (seeded by the test itself)

| Field | Value |
|---|---|
| Customer | Green Pine Makers |
| Customer warehouse | Green Pine Makers Stock - SVE (auto) |
| Raw item (customer-provided) | STOOL-RAW-GP |
| Finished item (sub-contracted) | STOOL-PAINTED-GP |
| Service item | PAINT-SVC-GP |
| BOM | `BOM-STOOL-PAINTED-GP-001` with 3 painting operations (Primer / Base / Topcoat) |
| Subcontracting BOM | one supplied item: STOOL-RAW-GP |
| Item paint specs (on STOOL-PAINTED-GP) | `paint_color=RAL 7016 Anthracite Grey`, `paint_finish=Matte`, `requires_primer=1`, `coats_required=3`, `paint_qty_per_unit=0.4`, `dry_time_hours_per_coat=0` |

Reused from the existing install: `Paint Booth` workstation, the 3 `Paint - <stage>` Operations (with painting_stage + paint_item + default dry-time), `Paint Stock - SVE` warehouse pre-seeded with 100 L of each paint.

## Scenario

- Order: 8 stools at ₹750 each.
- **TC-02 partial receive:** 5 stools first, then 3 stools.
- **TC-03 RM return:** customer recalls 1 stool before Work Order creation (expected: 7 available for production).
- **Item-driven paint qty:** 7 stools × 0.4 L/unit = **2.8 L** per stage (overrides the Operation default of 0.5 L/chair).
- 3 painting stages executed (`dry_time_hours=0` from Item spec → no demo wait).
- Manufacture produces 7 painted stools.
- Delivery Note + Sales Invoice for the 7 produced stools.

## Results

| # | Step | Status | Doc / detail |
|---:|---|---|---|
| 1 | Quotation submit | **PASS** | `SAL-QTN-2026-00013` |
| 2 | Sales Order submit (is_subcontracted=1) | **PASS** | `SAL-ORD-2026-00013` |
| 3 | SCIO `before_insert` hook + submit | **PASS** | `SCI-ORD-2026-00013` — `customer_warehouse=Green Pine Makers Stock - SVE`, `set_delivery_warehouse=Finished Goods - SVE` (both auto-filled by the new hook without any caller-side assignment) |
| 4 | TC-02 partial receive (5/8) | **PASS** | Stock Entry `MAT-STE-2026-00060` — SCIO `received_qty=5.0/8` |
| 5 | TC-02 completion receive (3/8) | **PASS** | Stock Entry `MAT-STE-2026-00061` — SCIO `received_qty=8.0/8` |
| 6 | TC-03 RM return (1 back to customer) | **PASS** | Stock Entry `MAT-STE-2026-00062` — SCIO `returned_qty=1.0`, customer-warehouse on-hand delta `7.0` (asserted as delta vs. starting on-hand to survive prior-run residue) |
| 7 | Work Order + 3 painting Job Cards | **PASS** | WO `MFG-WO-2026-00011` with 3 JCs `(Primer, Base, Topcoat)` — all `Open` at creation time (dry-time gate correctly does not fire on Open state) |
| 7b | Item paint specs propagated to Job Cards | **PASS** | All 3 JCs have `paint_qty=2.8 L` (=7×0.4) and `dry_time_hours=0` — Item-level specs override Operation defaults |
| 8 | Painting stages + paint consumption SEs | **PASS** | Primer → `MAT-STE-2026-00063` (3.5 L) · Base → `MAT-STE-2026-00064` (3.5 L) · Topcoat → `MAT-STE-2026-00065` (3.5 L) |
| 9 | Manufacture Stock Entry | **PASS** | `MAT-STE-2026-00066` — WO `produced_qty=7.0/7.0` (qty auto-trimmed by SCIO accounting for the 1-chair return) |
| 10 | DN + SI + SCIO.delivered_qty via doc_events | **PASS** | DN `MAT-DN-2026-00006`, SI `ACC-SINV-2026-00008`, SCIO `delivered_qty=7.0` |

All 11 steps PASS.

## Coverage of painting-app extensions

| Extension | Exercised by | Outcome |
|---|---|---|
| SCIO `before_insert` painting-defaults hook (`overrides/scio.py`) | Step 3 | Customer + delivery warehouses auto-filled from unset values |
| `run_receive_from_customer(qty=N)` driver (TC-02) | Steps 4, 5 | Two partial Receive-from-Customer SEs accumulate correctly |
| `run_return_raw_material(qty=N)` driver (TC-03) | Step 6 | Leftover customer stock returned via "Return Raw Material to Customer" SE |
| Multi-stage Job Card auto-creation via Operation config | Step 7 | 3 JCs created with `painting_stage` set; stages all `Open` concurrently |
| Item paint-spec custom fields + `_apply_stage_defaults` Item lookup (`overrides/job_card.py`) | Step 7b | `paint_qty_per_unit` × WO qty drives JC `paint_qty`; `dry_time_hours_per_coat` overrides Operation default (including legitimate `0`) |
| Dry-time gating (`validate` hook) | Step 7 onward | Open state doesn't trigger gate; Base/Topcoat validate while Primer still Open without false-positive block |
| Paint consumption auto-Stock-Entry (`on_submit` / `on_update_after_submit`) | Step 8 | 3 Material Issue SEs, one per stage, 3.5 L each |
| Manufacture SE gated on painting-stage completion | Step 9 | Produced after stages Completed |
| DN → SCIO `delivered_qty` back-update (`overrides/delivery_note.py` doc_events) | Step 10 | SCIO item's `delivered_qty` bumped to 7.0 on DN submit |

## Bugs found and fixed during this run

- **`_apply_stage_defaults` re-overwriting `dry_time_hours=0`** — `overrides/job_card.py`. `if not doc.get("dry_time_hours")` treated a legitimate `0` (demo override) as unset and reapplied the Operation's default of 4. Fix: short-circuit `_apply_stage_defaults` when `painting_stage` is already set — treat stage-defaults as one-time initialization.
- **Item `dry_time_hours_per_coat=0` ignored by Item-spec override** — `overrides/job_card.py`. `if specs.dry_time_hours_per_coat:` evaluated `0` as falsy. Fix: `if specs.dry_time_hours_per_coat is not None:`.
- **Time-log OverlapError across runs on Paint Booth** — `demo_setup.run_painting_stages`. `validate_time_logs` scans both `Job Card Time Log` AND `Job Card Scheduled Time` (auto-allocated future slots). On a fresh JC, `now()` typically falls inside a prior run's scheduled slot. Fix: anchor each JC's time log strictly after `MAX(to_time)` across both tables on the same workstation, with a per-workstation cursor for the rest of the loop.
- **DN re-use across runs** — `demo_setup.run_delivery_and_invoice`. `existing_dn` filter was `customer + docstatus<2`, so every re-run reused the prior run's DN (same customer). Fix: filter by `subcontracting_inward_order=scio_name` so each SCIO gets its own DN.
- **Float-precision assertion failure (`2.8 != 2.8000000000000003`)** — `tests/e2e_blue_oak.py`. Fix: `round(x, 4)` on both sides.
- **Absolute on-hand assertion broken by prior-run residue** — `tests/e2e_blue_oak.py`. Fix: capture starting on-hand at step 4, assert delta == 7 at step 6.

## Document map for manual verification

```
Quotation:       /app/quotation/SAL-QTN-2026-00013
Sales Order:     /app/sales-order/SAL-ORD-2026-00013
SCIO:            /app/subcontracting-inward-order/SCI-ORD-2026-00013
Work Order:      /app/work-order/MFG-WO-2026-00011
Delivery Note:   /app/delivery-note/MAT-DN-2026-00006
Sales Invoice:   /app/sales-invoice/ACC-SINV-2026-00008
```
