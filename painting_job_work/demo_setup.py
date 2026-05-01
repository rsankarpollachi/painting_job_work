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

	print("Paint items:")
	for code, name in [
		("PAINT-PRIMER", "Primer Paint"),
		("PAINT-BASE", "Base Paint"),
		("PAINT-TOPCOAT", "Topcoat Paint"),
	]:
		_upsert(
			"Item",
			{"item_code": code},
			{
				"item_code": code,
				"item_name": name,
				"item_group": "Raw Material",
				"stock_uom": "Litre",
				"is_stock_item": 1,
				"is_purchase_item": 1,
			},
		)

	print("Paint Warehouse:")
	paint_wh = _ensure_paint_warehouse(company)

	print("Painting Workstation:")
	_upsert(
		"Workstation",
		{"workstation_name": "Paint Booth"},
		{
			"workstation_name": "Paint Booth",
			"hour_rate_electricity": 0,
			"hour_rate_consumable": 0,
			"hour_rate_rent": 0,
			"hour_rate_labour": 0,
		},
	)

	print("Painting Operations:")
	for stage, paint_item in [
		("Primer", "PAINT-PRIMER"),
		("Base", "PAINT-BASE"),
		("Topcoat", "PAINT-TOPCOAT"),
	]:
		op_name = f"Paint - {stage}"
		body = {
			"name": op_name,
			"workstation": "Paint Booth",
			"painting_stage": stage,
			"default_paint_item": paint_item,
			"default_paint_warehouse": paint_wh,
			"default_dry_time_hours": 4,
		}
		_upsert("Operation", {"name": op_name}, body)

	print("Stock raw paint inventory (one-time top-up):")
	_seed_paint_stock(company, paint_wh)

	print("BOM (regular) for CHAIR-PAINTED:")
	existing_bom = frappe.db.exists(
		"BOM", {"item": "CHAIR-PAINTED", "is_active": 1, "is_default": 1}
	)
	if existing_bom:
		bom_name = existing_bom
		has_ops = frappe.db.get_value("BOM", bom_name, "with_operations")
		if not has_ops:
			print(f"  amending BOM {bom_name} to add painting operations...")
			bom_name = _amend_bom_with_painting_ops(bom_name, company)
		else:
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
				"with_operations": 1,
				"items": [
					{
						"item_code": "CHAIR-RAW",
						"qty": 1,
						"uom": "Nos",
						"rate": 0,
						"allow_alternative_item": 0,
					},
				],
				"operations": [
					{
						"operation": "Paint - Primer",
						"workstation": "Paint Booth",
						"time_in_mins": 30,
						"hour_rate": 0,
					},
					{
						"operation": "Paint - Base",
						"workstation": "Paint Booth",
						"time_in_mins": 45,
						"hour_rate": 0,
					},
					{
						"operation": "Paint - Topcoat",
						"workstation": "Paint Booth",
						"time_in_mins": 30,
						"hour_rate": 0,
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


def _amend_bom_with_painting_ops(bom_name, company):
	"""Add painting operations to an existing submitted BOM via direct insert.

	A clean amend would require cancelling the BOM, which is blocked when
	a SCIO/Work Order is already linked. For demo purposes we insert the
	child rows directly so future Work Orders pick up the operations.
	"""
	import time

	ops = [
		("Paint - Primer", 30),
		("Paint - Base", 45),
		("Paint - Topcoat", 30),
	]
	for idx, (op_name, mins) in enumerate(ops, start=1):
		exists = frappe.db.exists(
			"BOM Operation", {"parent": bom_name, "operation": op_name}
		)
		if exists:
			print(f"  exists: BOM Operation {op_name} on {bom_name}")
			continue
		row_name = f"bompo{int(time.time() * 1000)}{idx}"
		frappe.db.sql(
			"""
			INSERT INTO `tabBOM Operation`
				(name, creation, modified, owner, modified_by, docstatus, idx,
				 parent, parentfield, parenttype,
				 operation, workstation, time_in_mins, hour_rate, base_hour_rate,
				 operating_cost, base_operating_cost, fixed_time)
			VALUES
				(%(name)s, NOW(), NOW(), 'Administrator', 'Administrator', 1, %(idx)s,
				 %(parent)s, 'operations', 'BOM',
				 %(op)s, 'Paint Booth', %(mins)s, 0, 0,
				 0, 0, 0)
			""",
			{
				"name": row_name,
				"idx": idx,
				"parent": bom_name,
				"op": op_name,
				"mins": mins,
			},
		)
		print(f"  inserted: BOM Operation {op_name} ({mins} min) on {bom_name}")

	frappe.db.set_value("BOM", bom_name, "with_operations", 1)
	return bom_name


def _ensure_paint_warehouse(company):
	existing = frappe.db.get_value(
		"Warehouse",
		{"warehouse_name": "Paint Stock", "company": company, "disabled": 0},
		"name",
	)
	if existing:
		print(f"  exists: Warehouse {existing}")
		return existing
	parent = frappe.db.get_value(
		"Warehouse", {"company": company, "is_group": 1}, "name"
	)
	wh = frappe.get_doc({
		"doctype": "Warehouse",
		"warehouse_name": "Paint Stock",
		"company": company,
		"parent_warehouse": parent,
		"is_group": 0,
	})
	wh.insert(ignore_permissions=True)
	print(f"  created: Warehouse {wh.name}")
	return wh.name


def _seed_paint_stock(company, paint_warehouse):
	"""One-time top-up: 100L each of primer/base/topcoat at ₹500/L."""
	for code in ("PAINT-PRIMER", "PAINT-BASE", "PAINT-TOPCOAT"):
		on_hand = flt(
			frappe.db.get_value(
				"Bin", {"item_code": code, "warehouse": paint_warehouse}, "actual_qty"
			)
		)
		if on_hand >= 100:
			print(f"  exists: stock for {code} ({on_hand} L)")
			continue
		se = frappe.get_doc({
			"doctype": "Stock Entry",
			"stock_entry_type": "Material Receipt",
			"company": company,
			"items": [
				{
					"item_code": code,
					"qty": 100,
					"t_warehouse": paint_warehouse,
					"basic_rate": 500,
					"uom": "Litre",
				}
			],
		})
		se.insert(ignore_permissions=True)
		se.submit()
		print(f"  receipt: {code} 100 L @ ₹500 ({se.name})")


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


def _ensure_scio(so_name):
	"""Build a draft SCIO from a submitted Sales Order.

	Painting defaults (customer_warehouse, delivery_warehouse) are filled
	in by the `before_insert` hook on Subcontracting Inward Order, so this
	function does not need to set them explicitly.
	"""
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
	_ensure_customer_warehouse(company, "Acme Furniture")

	print("Quotation:")
	quotation_name = _ensure_quotation()

	print("Sales Order:")
	so_name = _ensure_sales_order(quotation_name)

	print("Subcontracting Inward Order (draft):")
	scio_name = _ensure_scio(so_name)

	frappe.db.commit()
	print("Done.")
	print("")
	print("Open in UI:")
	print(f"  Quotation: /app/quotation/{quotation_name}")
	print(f"  Sales Order: /app/sales-order/{so_name}")
	print(f"  SCIO (draft): /app/subcontracting-inward-order/{scio_name}")


def _resolve_single_scio(scio_name=None, require_submitted=True):
	if scio_name:
		return scio_name
	filters = {"docstatus": 1} if require_submitted else {"docstatus": ["<", 2]}
	scios = frappe.get_all("Subcontracting Inward Order", filters=filters, pluck="name")
	if len(scios) != 1:
		frappe.throw(f"Expected exactly one SCIO, found {len(scios)}: {scios}")
	return scios[0]


def run_receive_from_customer(scio_name=None, qty=None):
	"""Create & submit a Receive-from-Customer Stock Entry for the SCIO.

	`qty` limits the receipt quantity per RM line (for partial-receive
	scenarios, TC-02). Leave `qty` blank to receive the full outstanding
	quantity the SCIO asks for. Idempotent: after a full receipt, further
	calls short-circuit.
	"""
	scio_name = _resolve_single_scio(scio_name)
	print(f"SCIO: {scio_name}")
	scio = frappe.get_doc("Subcontracting Inward Order", scio_name)

	se_dict = scio.make_rm_stock_entry_inward()
	se_dict = dict(se_dict)
	items = se_dict.get("items") or []
	if not items:
		print("  Nothing left to receive.")
		return

	if qty is not None:
		qty = flt(qty)
		for row in items:
			row["qty"] = min(flt(row.get("qty")), qty)
			row["transfer_qty"] = row["qty"]

	se_dict["items"] = [r for r in items if flt(r.get("qty")) > 0]
	if not se_dict["items"]:
		print("  Nothing to receive after applying qty filter.")
		return

	se = frappe.get_doc(se_dict)
	se.insert(ignore_permissions=True)
	se.submit()
	frappe.db.commit()
	total = sum(flt(r.qty) for r in se.items)
	print(f"  created & submitted: Stock Entry {se.name} (qty {total})")
	print(f"  SCIO: /app/subcontracting-inward-order/{scio_name}")
	print(f"  Stock Entry: /app/stock-entry/{se.name}")
	return se.name


def run_return_raw_material(scio_name=None, qty=None):
	"""Create & submit a Return-Raw-Material-to-Customer SE (TC-03).

	Returns leftover raw material from the customer warehouse back to the
	customer (e.g. customer over-shipped, or cancelled mid-order). `qty`
	caps the return quantity per RM line; leave blank to return the full
	returnable balance (received − work-order-consumed − already-returned).
	"""
	scio_name = _resolve_single_scio(scio_name)
	print(f"SCIO: {scio_name}")
	scio = frappe.get_doc("Subcontracting Inward Order", scio_name)

	se_dict = scio.make_rm_return()
	se_dict = dict(se_dict)
	items = se_dict.get("items") or []
	items = [r for r in items if flt(r.get("qty")) > 0]
	if not items:
		print("  Nothing to return (no unused received qty).")
		return

	if qty is not None:
		qty = flt(qty)
		for row in items:
			row["qty"] = min(flt(row.get("qty")), qty)
			row["transfer_qty"] = row["qty"]
		items = [r for r in items if flt(r.get("qty")) > 0]

	se_dict["items"] = items
	se = frappe.get_doc(se_dict)
	se.insert(ignore_permissions=True)
	se.submit()
	frappe.db.commit()
	total = sum(flt(r.qty) for r in se.items)
	print(f"  created & submitted: Stock Entry {se.name} (returned {total})")
	print(f"  SCIO: /app/subcontracting-inward-order/{scio_name}")
	print(f"  Stock Entry: /app/stock-entry/{se.name}")
	return se.name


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
	# Commit so the WO + auto-created Job Cards survive even if the
	# Manufacture SE step below fails (it requires JCs to be completed).
	frappe.db.commit()

	open_painting_jcs = frappe.get_all(
		"Job Card",
		filters={"work_order": wo.name, "painting_stage": ["!=", ""], "status": ["!=", "Completed"]},
		pluck="name",
	)
	if open_painting_jcs:
		print(
			f"  Painting stages incomplete ({len(open_painting_jcs)} JCs). "
			"Run painting_job_work.demo_setup.run_painting_stages first."
		)
		print(f"  WO: /app/work-order/{wo.name}")
		return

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


def run_painting_stages(wo_name=None, paint_qty_per_chair=1.0):
	"""Walk Job Cards through Primer -> Base -> Topcoat, recording paint.

	For each painting-stage Job Card on the Work Order:
	  - sets paint_qty = qty * paint_qty_per_chair
	  - sets dry_time_hours = 0 (so demo doesn't have to wait)
	  - submits the JC and marks it Completed
	  - completion triggers a Material Issue Stock Entry (paint consumption)
	"""
	from datetime import timedelta

	from frappe.utils import get_datetime, now_datetime

	if not wo_name:
		wos = frappe.get_all(
			"Work Order",
			filters={"docstatus": 1, "status": ["!=", "Completed"]},
			pluck="name",
			order_by="creation desc",
		)
		if not wos:
			frappe.throw("No active Work Order found.")
		wo_name = wos[0]

	print(f"Work Order: {wo_name}")
	wo = frappe.get_doc("Work Order", wo_name)
	jcs = frappe.get_all(
		"Job Card",
		filters={"work_order": wo_name, "painting_stage": ["in", ["Primer", "Base", "Topcoat"]]},
		fields=["name", "painting_stage", "status", "paint_consumption_se"],
	)
	stage_order = {"Primer": 0, "Base": 1, "Topcoat": 2}
	jcs.sort(key=lambda j: stage_order.get(j.painting_stage, 99))

	if not jcs:
		print("  No painting-stage Job Cards on this Work Order.")
		return

	# Stagger each JC's time log so they don't collide with each other or
	# with prior demo runs on the same workstation (ERPNext raises
	# OverlapError otherwise). Anchor strictly after the latest existing
	# time log on each workstation so re-runs never overlap older JCs.
	cursor = {}
	for entry in jcs:
		if entry.status == "Completed" and entry.paint_consumption_se:
			print(f"  skip: {entry.name} ({entry.painting_stage}) already done with SE {entry.paint_consumption_se}")
			continue

		jc = frappe.get_doc("Job Card", entry.name)
		paint_qty = flt(wo.qty) * flt(paint_qty_per_chair)
		jc.paint_qty = paint_qty
		jc.dry_time_hours = 0  # zero for demo so next stage isn't gated by drying
		if not jc.time_logs:
			ws = jc.workstation or ""
			anchor = cursor.get(ws)
			if not anchor:
				# Validate_time_logs scans both Job Card Time Log AND Job Card
				# Scheduled Time (auto-allocated slots). Anchor strictly after
				# the latest of either on this workstation, else our window
				# falls inside a prior run's scheduled slot.
				latest = frappe.db.sql(
					"""
					SELECT GREATEST(
						COALESCE((SELECT MAX(jctl.to_time)
						          FROM `tabJob Card Time Log` jctl
						          JOIN `tabJob Card` jc ON jc.name = jctl.parent
						          WHERE jc.workstation = %(ws)s AND jc.docstatus < 2), '1970-01-01'),
						COALESCE((SELECT MAX(jcst.to_time)
						          FROM `tabJob Card Scheduled Time` jcst
						          JOIN `tabJob Card` jc ON jc.name = jcst.parent
						          WHERE jc.workstation = %(ws)s AND jc.docstatus < 2), '1970-01-01')
					)
					""",
					{"ws": ws},
				)
				latest_to = latest and latest[0] and latest[0][0]
				now = now_datetime()
				anchor = max(get_datetime(latest_to), now) if latest_to else now
			start = anchor + timedelta(seconds=1)
			end = start + timedelta(seconds=1)
			cursor[ws] = end
			jc.append(
				"time_logs",
				{
					"from_time": start,
					"to_time": end,
					"time_in_mins": 1,
					"completed_qty": wo.qty,
				},
			)
		jc.status = "Completed"
		if jc.docstatus == 0:
			jc.save()
			jc.submit()
		else:
			jc.save()  # triggers on_update_after_submit -> consumes paint
		jc.reload()
		print(
			f"  done: {jc.name} stage={jc.painting_stage} paint_qty={paint_qty} "
			f"se={jc.paint_consumption_se}"
		)

	frappe.db.commit()
	print("Done. Now run painting_job_work.demo_setup.run_manufacture for the SE step.")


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
		filters={"subcontracting_inward_order": scio_name, "docstatus": ["<", 2]},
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
