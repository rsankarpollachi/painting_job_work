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
| Material in (DC) | Subcontracting Inward Order + Stock Entry "Receive from Customer" | item must have `is_customer_provided_item=1` |
| Painting | Job Card with operations: Primer, Base, Topcoat | one Job Card per stage or one with multiple operations — TBD |
| Material out | Stock Entry "Subcontracting Delivery" → Delivery Note | |
| Bill | Sales Invoice from Sales Order | service line only |

## Open design questions

- **Job Card structure**: one Job Card per painting stage, or one Job Card with three operations? Multiple cards give clearer per-stage costing and team handoffs but more clicks.
- **Quotation revisioning**: use Frappe's built-in amend flow or a custom "Revision No." field?
- **Customer warehouse model**: one shared "Customer Material" warehouse or one per customer? Per-customer gives clearer reporting; shared is simpler.
- **Paint consumption tracking**: do we track our own paint stock as raw material consumed? Probably yes — paint is OUR cost, even though chairs aren't.

## What this app must add (the real scope)

Everything the customer flow needs that ERPNext doesn't ship out of the box:

1. **Item-level paint specs** — color code, finish (matte/gloss/satin), primer required, dry time. Custom Field on Item.
2. **Quotation template** for painting — pre-populated T&Cs, assumptions section, min-qty enforcement.
3. **Print formats** — proposal PDF (customer-facing), Job Card with paint specs, Delivery Note with before/after photos field.
4. **Reports** — customer-owned stock on hand, job aging by stage, paint consumption by SKU.
5. **Quotation → SCIO automation** — once SO is confirmed, draft a Subcontracting Inward Order for the expected receipt.
6. **Notifications** — proposal sent / approved, material received, ready for delivery, invoice raised.

## Out of scope (for v1)

- Per-item serial tracking (batch-level only).
- Multi-currency invoicing (assume INR).
- Online customer portal for proposal approval.
- Paint mixing / formula management.
