"""Seed data for exercising the painting-job-work flow end-to-end.

Idempotent: safe to re-run. Creates one Customer, three Items (service,
customer-provided raw, finished good), a regular BOM for the finished good,
and a Subcontracting BOM linking the three.

Run with:
    bench --site painting.localhost execute \
        painting_job_work.demo_setup.create_demo_data
"""

import frappe
from frappe.utils import add_days, flt, today


def _get_default_company():
	company = frappe.db.get_single_value("Global Defaults", "default_company")
	if not company:
		companies = frappe.get_all("Company", pluck="name", limit=1)
		if not companies:
			frappe.throw("No Company found — complete the setup wizard first.")
		company = companies[0]
	return company


def _upsert(doctype, filters, body):
	name = frappe.db.exists(doctype, filters)
	if name:
		print(f"  exists: {doctype} {name}")
		return name
	doc = frappe.get_doc({"doctype": doctype, **body})
	doc.insert(ignore_permissions=True)
	print(f"  created: {doctype} {doc.name}")
	return doc.name


def create_demo_data():
	company = _get_default_company()
	print(f"Using company: {company}")

	print("Customer:")
	_upsert(
		"Customer",
		{"customer_name": "Acme Furniture"},
		{
			"customer_name": "Acme Furniture",
			"customer_group": "Commercial",
			"territory": "India",
		},
	)

	print("Items:")
	_upsert(
		"Item",
		{"item_code": "PAINT-SERVICE"},
		{
			"item_code": "PAINT-SERVICE",
			"item_name": "Painting Service",
			"item_group": "Services",
			"stock_uom": "Nos",
			"is_stock_item": 0,
		},
	)
	_upsert(
		"Item",
		{"item_code": "CHAIR-RAW"},
		{
			"item_code": "CHAIR-RAW",
			"item_name": "Raw Chair (Customer)",
			"item_group": "Raw Material",
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"is_customer_provided_item": 1,
			"customer": "Acme Furniture",
			"is_purchase_item": 0,
		},
	)
	_upsert(
		"Item",
		{"item_code": "CHAIR-PAINTED"},
		{
			"item_code": "CHAIR-PAINTED",
			"item_name": "Painted Chair",
			"item_group": "Products",
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"is_sub_contracted_item": 1,
		},
	)

	print("BOM (regular) for CHAIR-PAINTED:")
	existing_bom = frappe.db.exists(
		"BOM", {"item": "CHAIR-PAINTED", "is_active": 1, "is_default": 1}
	)
	if existing_bom:
		bom_name = existing_bom
		print(f"  exists: BOM {bom_name}")
	else:
		bom = frappe.get_doc(
			{
				"doctype": "BOM",
				"item": "CHAIR-PAINTED",
				"quantity": 1,
				"company": company,
				"currency": "INR",
				"conversion_rate": 1,
				"is_active": 1,
				"is_default": 1,
				"items": [
					{
						"item_code": "CHAIR-RAW",
						"qty": 1,
						"uom": "Nos",
						"rate": 0,
						"allow_alternative_item": 0,
					},
				],
			}
		)
		bom.insert(ignore_permissions=True)
		bom.submit()
		bom_name = bom.name
		print(f"  created & submitted: BOM {bom_name}")

	print("Subcontracting BOM:")
	_upsert(
		"Subcontracting BOM",
		{"finished_good": "CHAIR-PAINTED", "is_active": 1},
		{
			"finished_good": "CHAIR-PAINTED",
			"finished_good_qty": 1,
			"finished_good_uom": "Nos",
			"finished_good_bom": bom_name,
			"service_item": "PAINT-SERVICE",
			"service_item_qty": 1,
			"service_item_uom": "Nos",
			"conversion_factor": 1,
			"is_active": 1,
			"supplied_items": [
				{"rm_item_code": "CHAIR-RAW", "qty": 1, "stock_uom": "Nos"},
			],
		},
	)

	frappe.db.commit()
	print("Done.")


def _ensure_customer_warehouse(company, customer):
	"""Create a customer-linked warehouse if one doesn't exist.

	SCIO validation requires `Warehouse.customer == scio.customer`.
	"""
	existing = frappe.db.get_value(
		"Warehouse",
		{"customer": customer, "disabled": 0, "is_rejected_warehouse": 0, "company": company},
		"name",
	)
	if existing:
		print(f"  exists: Warehouse {existing}")
		return existing

	parent = frappe.db.get_value(
		"Warehouse", {"company": company, "is_group": 1}, "name"
	)
	wh = frappe.get_doc(
		{
			"doctype": "Warehouse",
			"warehouse_name": f"{customer} Stock",
			"company": company,
			"customer": customer,
			"parent_warehouse": parent,
			"is_group": 0,
		}
	)
	wh.insert(ignore_permissions=True)
	print(f"  created: Warehouse {wh.name}")
	return wh.name


def _ensure_quotation():
	existing = frappe.db.sql(
		"""
		SELECT DISTINCT q.name
		FROM `tabQuotation` q
		JOIN `tabQuotation Item` qi ON qi.parent = q.name
		WHERE q.party_name = 'Acme Furniture'
		  AND q.docstatus = 1
		  AND qi.item_code = 'PAINT-SERVICE'
		LIMIT 1
		"""
	)
	if existing:
		print(f"  exists: Quotation {existing[0][0]}")
		return existing[0][0]
	quotation = frappe.get_doc(
		{
			"doctype": "Quotation",
			"quotation_to": "Customer",
			"party_name": "Acme Furniture",
			"transaction_date": today(),
			"valid_till": add_days(today(), 30),
			"items": [
				{
					"item_code": "PAINT-SERVICE",
					"qty": 10,
					"rate": 500,
					"uom": "Nos",
				},
			],
			"terms": (
				"1. Minimum order quantity: 10 pcs.\n"
				"2. Customer to supply raw chairs via Delivery Challan.\n"
				"3. Validity: 30 days from quote date.\n"
				"4. Payment: 50% advance, balance on delivery.\n"
				"5. Turnaround: 7 working days from material receipt."
			),
		}
	)
	quotation.insert(ignore_permissions=True)
	quotation.submit()
	print(f"  created & submitted: {quotation.name}")
	return quotation.name


def _ensure_sales_order(quotation_name):
	existing = frappe.db.sql(
		"""
		SELECT DISTINCT so.name
		FROM `tabSales Order` so
		JOIN `tabSales Order Item` soi ON soi.parent = so.name
		WHERE soi.prevdoc_docname = %s AND so.docstatus = 1
		""",
		(quotation_name,),
	)
	if existing:
		name = existing[0][0]
		print(f"  exists: Sales Order {name}")
		return name
	so = frappe.get_doc(
		{
			"doctype": "Sales Order",
			"customer": "Acme Furniture",
			"transaction_date": today(),
			"delivery_date": add_days(today(), 14),
			"is_subcontracted": 1,
			"items": [
				{
					"item_code": "PAINT-SERVICE",
					"qty": 10,
					"rate": 500,
					"uom": "Nos",
					"delivery_date": add_days(today(), 14),
					"fg_item": "CHAIR-PAINTED",
					"fg_item_qty": 10,
					"prevdoc_docname": quotation_name,
				},
			],
		}
	)
	so.insert(ignore_permissions=True)
	so.submit()
	print(f"  created & submitted: {so.name}")
	return so.name


def _ensure_scio(so_name, customer_warehouse, delivery_warehouse):
	from erpnext.selling.doctype.sales_order.sales_order import (
		make_subcontracting_inward_order,
	)

	existing = frappe.db.get_value(
		"Subcontracting Inward Order",
		{"sales_order": so_name, "docstatus": ["<", 2]},
		"name",
	)
	if existing:
		print(f"  exists: Subcontracting Inward Order {existing}")
		return existing

	scio = make_subcontracting_inward_order(so_name)
	scio.customer_warehouse = customer_warehouse
	scio.set_delivery_warehouse = delivery_warehouse
	for item in scio.get("items") or []:
		item.delivery_warehouse = delivery_warehouse
	scio.insert(ignore_permissions=True)
	print(f"  created (draft): {scio.name}")
	return scio.name


def create_demo_transactions():
	"""Create a Quotation → Sales Order → draft Subcontracting Inward Order
	for the demo masters. Idempotent: re-entrant at any partial-completion
	point (reuses existing docs for the same quotation title).

	Quotation and Sales Order are submitted; SCIO is left as draft so the
	user can walk through the form and submit it manually.
	"""
	company = _get_default_company()

	print("Customer Warehouse:")
	customer_warehouse = _ensure_customer_warehouse(company, "Acme Furniture")
	delivery_warehouse = frappe.db.get_value(
		"Warehouse",
		{"warehouse_name": "Finished Goods", "company": company},
		"name",
	) or frappe.db.get_value(
		"Warehouse",
		{"company": company, "is_group": 0, "customer": ["in", ["", None]]},
		"name",
	)

	print("Quotation:")
	quotation_name = _ensure_quotation()

	print("Sales Order:")
	so_name = _ensure_sales_order(quotation_name)

	print("Subcontracting Inward Order (draft):")
	scio_name = _ensure_scio(so_name, customer_warehouse, delivery_warehouse)

	frappe.db.commit()
	print("Done.")
	print("")
	print("Open in UI:")
	print(f"  Quotation: /app/quotation/{quotation_name}")
	print(f"  Sales Order: /app/sales-order/{so_name}")
	print(f"  SCIO (draft): /app/subcontracting-inward-order/{scio_name}")


def run_manufacture(scio_name=None):
	"""Drive the Manufacture step on a submitted SCIO.

	Creates a Work Order from the SCIO, submits it, then creates and
	submits a Manufacture-purpose Stock Entry against that Work Order.

	Call with a specific SCIO, or leave blank to pick the only open one.
	"""
	from erpnext.manufacturing.doctype.work_order.work_order import (
		make_stock_entry as make_wo_stock_entry,
	)

	if not scio_name:
		open_scios = frappe.get_all(
			"Subcontracting Inward Order",
			filters={"docstatus": 1, "status": ["!=", "Closed"]},
			pluck="name",
		)
		if len(open_scios) != 1:
			frappe.throw(
				f"Expected exactly one open SCIO, found {len(open_scios)}: {open_scios}"
			)
		scio_name = open_scios[0]

	print(f"SCIO: {scio_name}")
	scio = frappe.get_doc("Subcontracting Inward Order", scio_name)

	print("Work Order:")
	existing_wo = frappe.get_all(
		"Work Order",
		filters={"subcontracting_inward_order": scio_name, "docstatus": ["<", 2]},
		pluck="name",
	)
	if existing_wo:
		wo_name = existing_wo[0]
		print(f"  exists: Work Order {wo_name}")
	else:
		scio.make_work_order()
		wo_name = frappe.get_all(
			"Work Order",
			filters={"subcontracting_inward_order": scio_name, "docstatus": 0},
			pluck="name",
		)[0]
		print(f"  created: Work Order {wo_name}")

	wo = frappe.get_doc("Work Order", wo_name)
	if wo.docstatus == 0:
		wip = frappe.db.get_value(
			"Warehouse",
			{"warehouse_name": "Work In Progress", "company": wo.company},
			"name",
		)
		if wip and not wo.wip_warehouse:
			wo.wip_warehouse = wip
		wo.skip_transfer = 1
		wo.save()
		wo.submit()
		print(f"  submitted: Work Order {wo.name}")

	print("Manufacture Stock Entry:")
	wo.reload()
	remaining = flt(wo.qty) - flt(wo.produced_qty)
	if remaining <= 0:
		print(f"  already fully produced ({wo.produced_qty}/{wo.qty})")
		return

	se_dict = make_wo_stock_entry(wo.name, "Manufacture", qty=remaining)
	se = frappe.get_doc(se_dict)
	se.insert(ignore_permissions=True)
	se.submit()
	print(f"  created & submitted: Stock Entry {se.name} (qty {remaining})")

	frappe.db.commit()
	print("Done.")
	print(f"  SCIO: /app/subcontracting-inward-order/{scio_name}")
	print(f"  Work Order: /app/work-order/{wo.name}")
	print(f"  Stock Entry: /app/stock-entry/{se.name}")


def reset_delivery_and_invoice():
	"""Cancel any submitted DN and SI so run_delivery_and_invoice can redo them."""
	for si in frappe.get_all(
		"Sales Invoice", filters={"docstatus": 1}, pluck="name"
	):
		frappe.get_doc("Sales Invoice", si).cancel()
		print(f"  cancelled: Sales Invoice {si}")
	for dn in frappe.get_all(
		"Delivery Note", filters={"docstatus": 1}, pluck="name"
	):
		frappe.get_doc("Delivery Note", dn).cancel()
		print(f"  cancelled: Delivery Note {dn}")
	frappe.db.commit()
	print("Done.")


def run_delivery_and_invoice(scio_name=None):
	"""Ship painted items back via Delivery Note, then invoice the service.

	Cancels any existing "Subcontracting Delivery" Stock Entry on the SCIO
	(we use the DN instead for e-way bill compliance), then:
	  - creates a DN for the finished good (zero rate; customer-owned)
	  - creates a Sales Invoice from the Sales Order for the service line

	Call with a specific SCIO, or leave blank to pick the only one.
	"""
	from erpnext.selling.doctype.sales_order.sales_order import (
		make_sales_invoice,
	)

	if not scio_name:
		scios = frappe.get_all(
			"Subcontracting Inward Order",
			filters={"docstatus": 1},
			pluck="name",
		)
		if len(scios) != 1:
			frappe.throw(f"Expected exactly one SCIO, found {len(scios)}: {scios}")
		scio_name = scios[0]

	print(f"SCIO: {scio_name}")
	scio = frappe.get_doc("Subcontracting Inward Order", scio_name)

	print("Cancel Subcontracting Delivery SE (if any):")
	sc_delivery_ses = frappe.get_all(
		"Stock Entry",
		filters={
			"subcontracting_inward_order": scio_name,
			"purpose": "Subcontracting Delivery",
			"docstatus": 1,
		},
		pluck="name",
	)
	for se_name in sc_delivery_ses:
		se = frappe.get_doc("Stock Entry", se_name)
		se.cancel()
		print(f"  cancelled: Stock Entry {se_name}")
	if not sc_delivery_ses:
		print("  none to cancel")

	# Release the SCIO's FG stock reservation so DN can consume the stock.
	fg_item_codes = [it.item_code for it in scio.items]
	sres = frappe.get_all(
		"Stock Reservation Entry",
		filters={
			"voucher_type": "Subcontracting Inward Order",
			"voucher_no": scio_name,
			"item_code": ["in", fg_item_codes],
			"docstatus": 1,
		},
		pluck="name",
	)
	for sre_name in sres:
		sre = frappe.get_doc("Stock Reservation Entry", sre_name)
		sre.cancel()
		print(f"  cancelled: Stock Reservation Entry {sre_name}")

	scio.reload()

	print("Delivery Note:")
	existing_dn = frappe.get_all(
		"Delivery Note",
		filters={"customer": scio.customer, "docstatus": ["<", 2]},
		pluck="name",
	)
	if existing_dn:
		dn_name = existing_dn[0]
		print(f"  exists: Delivery Note {dn_name}")
	else:
		service_rate_by_fg = {}
		for svc in scio.service_items:
			service_rate_by_fg[svc.fg_item] = flt(svc.rate)
		dn_items = []
		for fg_item in scio.items:
			qty = flt(fg_item.produced_qty) - flt(fg_item.delivered_qty)
			if qty <= 0:
				continue
			declared_rate = service_rate_by_fg.get(fg_item.item_code, 1)
			dn_items.append(
				{
					"item_code": fg_item.item_code,
					"qty": qty,
					"uom": fg_item.stock_uom,
					"warehouse": fg_item.delivery_warehouse,
					"rate": declared_rate,
					"allow_zero_valuation_rate": 1,
					"scio_detail": fg_item.name,
				}
			)
		dn = frappe.get_doc(
			{
				"doctype": "Delivery Note",
				"customer": scio.customer,
				"company": scio.company,
				"posting_date": today(),
				"currency": "INR",
				"conversion_rate": 1,
				"disable_rounded_total": 1,
				"subcontracting_inward_order": scio_name,
				"items": dn_items,
			}
		)
		dn.insert(ignore_permissions=True)
		dn.submit()
		dn_name = dn.name
		print(f"  created & submitted: Delivery Note {dn_name}")

	print("Sales Invoice:")
	existing_si = frappe.db.sql(
		"""
		SELECT DISTINCT si.name
		FROM `tabSales Invoice` si
		JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
		WHERE sii.sales_order = %s AND si.docstatus < 2
		LIMIT 1
		""",
		(scio.sales_order,),
	)
	if existing_si:
		si_name = existing_si[0][0]
		print(f"  exists: Sales Invoice {si_name}")
	else:
		si = make_sales_invoice(scio.sales_order)
		si = frappe.get_doc(si)
		si.insert(ignore_permissions=True)
		si.submit()
		si_name = si.name
		print(f"  created & submitted: Sales Invoice {si_name}")

	frappe.db.commit()
	print("Done.")
	print(f"  SCIO: /app/subcontracting-inward-order/{scio_name}")
	print(f"  Delivery Note: /app/delivery-note/{dn_name}")
	print(f"  Sales Invoice: /app/sales-invoice/{si_name}")
