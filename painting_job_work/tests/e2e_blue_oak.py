"""End-to-end painting-job-work workflow test driver.

Seeds its own customer + items + BOM + Subcontracting BOM so it's
self-contained and doesn't collide with Acme/Blue Oak demo data. Then
walks the full document chain:

    Quotation -> Sales Order -> SCIO (before_insert hook fills defaults)
      -> partial Receive from Customer (TC-02)
      -> Return Raw Material to Customer (TC-03)
      -> Work Order + 3 painting Job Cards
      -> Paint consumption SEs per stage
      -> Manufacture SE
      -> Delivery Note + Sales Invoice

Emits results between RESULTS_JSON_BEGIN / END markers on stdout.

Run with:
    bench --site painting.localhost execute \
        painting_job_work.tests.e2e_blue_oak.run
"""

import json
import traceback
import uuid

import frappe
from frappe.utils import add_days, flt, today

from erpnext.selling.doctype.sales_order.sales_order import (
	make_subcontracting_inward_order,
)
from painting_job_work.demo_setup import (
	run_delivery_and_invoice,
	run_manufacture,
	run_painting_stages,
	run_receive_from_customer,
	run_return_raw_material,
)


CUSTOMER = "Green Pine Makers"
SVC_ITEM = "PAINT-SVC-GP"
RAW_ITEM = "STOOL-RAW-GP"
FG_ITEM = "STOOL-PAINTED-GP"


def run():
	_seed_masters()
	_run_flow()


def _seed_masters():
	company = frappe.db.get_single_value("Global Defaults", "default_company")
	parent_wh = frappe.db.get_value("Warehouse", {"company": company, "is_group": 1}, "name")

	def upsert(doctype, filters, body):
		name = frappe.db.exists(doctype, filters)
		if name:
			return name
		d = frappe.get_doc({"doctype": doctype, **body})
		d.insert(ignore_permissions=True)
		return d.name

	upsert(
		"Customer",
		{"customer_name": CUSTOMER},
		{"customer_name": CUSTOMER, "customer_group": "Commercial", "territory": "India"},
	)
	upsert(
		"Item",
		{"item_code": SVC_ITEM},
		{
			"item_code": SVC_ITEM,
			"item_name": "Painting Service (GP)",
			"item_group": "Services",
			"stock_uom": "Nos",
			"is_stock_item": 0,
		},
	)
	upsert(
		"Item",
		{"item_code": RAW_ITEM},
		{
			"item_code": RAW_ITEM,
			"item_name": "Raw Stool (GP)",
			"item_group": "Raw Material",
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"is_customer_provided_item": 1,
			"customer": CUSTOMER,
			"is_purchase_item": 0,
		},
	)
	upsert(
		"Item",
		{"item_code": FG_ITEM},
		{
			"item_code": FG_ITEM,
			"item_name": "Painted Stool (GP)",
			"item_group": "Products",
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"is_sub_contracted_item": 1,
		},
	)
	# Painting specs: set on every run so the test stays representative.
	frappe.db.set_value("Item", FG_ITEM, {
		"paint_color": "RAL 7016 Anthracite Grey",
		"paint_finish": "Matte",
		"requires_primer": 1,
		"coats_required": 3,
		"paint_qty_per_unit": 0.4,
		"dry_time_hours_per_coat": 0,
		"paint_notes": "Sand to 320 grit before primer.",
	})

	cw = frappe.db.get_value(
		"Warehouse",
		{"customer": CUSTOMER, "company": company, "disabled": 0},
		"name",
	)
	if not cw:
		w = frappe.get_doc({
			"doctype": "Warehouse",
			"warehouse_name": f"{CUSTOMER} Stock",
			"company": company,
			"customer": CUSTOMER,
			"parent_warehouse": parent_wh,
			"is_group": 0,
		})
		w.insert(ignore_permissions=True)

	bom_name = frappe.db.exists("BOM", {"item": FG_ITEM, "is_active": 1, "is_default": 1})
	if not bom_name:
		bom = frappe.get_doc({
			"doctype": "BOM",
			"item": FG_ITEM,
			"quantity": 1,
			"company": company,
			"currency": "INR",
			"conversion_rate": 1,
			"is_active": 1,
			"is_default": 1,
			"with_operations": 1,
			"items": [{"item_code": RAW_ITEM, "qty": 1, "uom": "Nos", "rate": 0}],
			"operations": [
				{"operation": "Paint - Primer", "workstation": "Paint Booth", "time_in_mins": 30, "hour_rate": 0},
				{"operation": "Paint - Base", "workstation": "Paint Booth", "time_in_mins": 45, "hour_rate": 0},
				{"operation": "Paint - Topcoat", "workstation": "Paint Booth", "time_in_mins": 30, "hour_rate": 0},
			],
		})
		bom.insert(ignore_permissions=True)
		bom.submit()
		bom_name = bom.name

	if not frappe.db.exists("Subcontracting BOM", {"finished_good": FG_ITEM, "is_active": 1}):
		sc = frappe.get_doc({
			"doctype": "Subcontracting BOM",
			"finished_good": FG_ITEM,
			"finished_good_qty": 1,
			"finished_good_uom": "Nos",
			"finished_good_bom": bom_name,
			"service_item": SVC_ITEM,
			"service_item_qty": 1,
			"service_item_uom": "Nos",
			"conversion_factor": 1,
			"is_active": 1,
			"supplied_items": [{"rm_item_code": RAW_ITEM, "qty": 1, "stock_uom": "Nos"}],
		})
		sc.insert(ignore_permissions=True)

	frappe.db.commit()


def _run_flow():
	results = []
	ctx = {"tag": uuid.uuid4().hex[:6]}

	def step(name, fn):
		try:
			out = fn()
			results.append({"step": name, "status": "PASS", "detail": str(out)})
			print(f"PASS  {name}  -> {out}")
		except Exception as e:
			results.append({"step": name, "status": "FAIL", "detail": f"{type(e).__name__}: {e}"})
			print(f"FAIL  {name}  -> {type(e).__name__}: {e}")
			traceback.print_exc()
			raise

	def _q():
		q = frappe.get_doc({
			"doctype": "Quotation",
			"quotation_to": "Customer",
			"party_name": CUSTOMER,
			"transaction_date": today(),
			"valid_till": add_days(today(), 30),
			"items": [{"item_code": SVC_ITEM, "qty": 8, "rate": 750, "uom": "Nos"}],
			"terms": f"E2E test {ctx['tag']}: 3-coat system, 50% advance, 7 working days.",
		})
		q.insert()
		q.submit()
		ctx["q"] = q.name
		return q.name

	step("1. Quotation submit", _q)

	def _so():
		so = frappe.get_doc({
			"doctype": "Sales Order",
			"customer": CUSTOMER,
			"transaction_date": today(),
			"delivery_date": add_days(today(), 14),
			"is_subcontracted": 1,
			"items": [{
				"item_code": SVC_ITEM,
				"qty": 8,
				"rate": 750,
				"uom": "Nos",
				"delivery_date": add_days(today(), 14),
				"fg_item": FG_ITEM,
				"fg_item_qty": 8,
				"prevdoc_docname": ctx["q"],
			}],
		})
		so.insert()
		so.submit()
		ctx["so"] = so.name
		return so.name

	step("2. Sales Order submit (is_subcontracted=1)", _so)

	def _scio():
		scio = make_subcontracting_inward_order(ctx["so"])
		scio.insert()
		assert scio.customer_warehouse, "before_insert hook did not fill customer_warehouse"
		assert scio.set_delivery_warehouse, "before_insert hook did not fill set_delivery_warehouse"
		assert all(it.delivery_warehouse for it in scio.items), "item delivery_warehouse missing"
		scio.submit()
		ctx["scio"] = scio.name
		ctx["cw"] = scio.customer_warehouse
		return f"{scio.name}  cw={scio.customer_warehouse}  dw={scio.set_delivery_warehouse}"

	step("3. SCIO before_insert hook + submit", _scio)

	def _r1():
		# Capture starting on-hand so subsequent on-hand assertions can be
		# computed as deltas. The site may already hold stock from earlier
		# test runs of this same fixture.
		ctx["on_hand_start"] = flt(frappe.db.get_value(
			"Bin", {"item_code": RAW_ITEM, "warehouse": ctx["cw"]}, "actual_qty"
		))
		se = run_receive_from_customer(scio_name=ctx["scio"], qty=5)
		scio = frappe.get_doc("Subcontracting Inward Order", ctx["scio"])
		rq = scio.received_items[0].received_qty
		assert rq == 5, f"expected received=5 got {rq}"
		return f"SE={se} received={rq}/8"

	step("4. TC-02 partial receive (5/8)", _r1)

	def _r2():
		se = run_receive_from_customer(scio_name=ctx["scio"], qty=3)
		scio = frappe.get_doc("Subcontracting Inward Order", ctx["scio"])
		rq = scio.received_items[0].received_qty
		assert rq == 8, f"expected received=8 got {rq}"
		return f"SE={se} received={rq}/8"

	step("5. TC-02 completion receive (3/8)", _r2)

	def _ret():
		se = run_return_raw_material(scio_name=ctx["scio"], qty=1)
		scio = frappe.get_doc("Subcontracting Inward Order", ctx["scio"])
		ri = scio.received_items[0]
		assert ri.returned_qty == 1, f"expected returned=1 got {ri.returned_qty}"
		bin_qty = flt(frappe.db.get_value("Bin", {"item_code": RAW_ITEM, "warehouse": ctx["cw"]}, "actual_qty"))
		delta = bin_qty - ctx["on_hand_start"]
		assert delta == 7, f"expected on-hand delta=7 (8 received - 1 returned) got {delta}"
		return f"SE={se} returned=1 on-hand-delta={delta}"

	step("6. TC-03 RM return (1 back to customer)", _ret)

	def _wo():
		run_manufacture(scio_name=ctx["scio"])
		wos = frappe.get_all("Work Order", filters={"subcontracting_inward_order": ctx["scio"]}, pluck="name")
		assert wos, "no Work Order created"
		ctx["wo"] = wos[0]
		jcs = frappe.get_all("Job Card", filters={"work_order": ctx["wo"]}, fields=["painting_stage", "status"])
		assert len(jcs) == 3, f"expected 3 Job Cards got {len(jcs)}"
		stages = sorted([(j.painting_stage, j.status) for j in jcs])
		return f"WO={ctx['wo']}  JCs={stages}"

	step("7. Work Order + 3 painting Job Cards created", _wo)

	def _item_specs():
		# Item paint specs should have flowed into each painting JC at create
		# time, via _apply_stage_defaults: dry_time_hours = item value, and
		# paint_qty = wo.qty * item.paint_qty_per_unit.
		wo_qty = flt(frappe.db.get_value("Work Order", ctx["wo"], "qty"))
		expected_qty = round(wo_qty * 0.4, 4)
		jcs = frappe.get_all(
			"Job Card",
			filters={"work_order": ctx["wo"], "painting_stage": ["in", ["Primer", "Base", "Topcoat"]]},
			fields=["name", "painting_stage", "paint_qty", "dry_time_hours"],
		)
		bad = [
			j for j in jcs
			if flt(j.dry_time_hours) != 0 or round(flt(j.paint_qty), 4) != expected_qty
		]
		assert not bad, f"Item-specs did not propagate to JCs: {bad}  (expected paint_qty={expected_qty}, dry_time=0)"
		return f"all 3 JCs have paint_qty={expected_qty} L, dry_time=0 h (from Item specs)"

	step("7b. Item paint specs propagated to Job Cards", _item_specs)

	def _stages():
		run_painting_stages(wo_name=ctx["wo"], paint_qty_per_chair=0.5)
		jcs = frappe.get_all(
			"Job Card",
			filters={"work_order": ctx["wo"], "painting_stage": ["in", ["Primer", "Base", "Topcoat"]]},
			fields=["painting_stage", "status", "paint_qty", "paint_consumption_se"],
		)
		assert all(j.status == "Completed" for j in jcs), f"not all JCs completed: {jcs}"
		assert all(j.paint_consumption_se for j in jcs), f"paint consumption SE missing: {jcs}"
		return str([(j.painting_stage, j.paint_consumption_se, j.paint_qty) for j in jcs])

	step("8. Painting stages + paint consumption SEs", _stages)

	def _mfg():
		run_manufacture(scio_name=ctx["scio"])
		w = frappe.get_doc("Work Order", ctx["wo"])
		assert w.produced_qty == 7, f"expected produced=7 got {w.produced_qty}"
		return f"produced={w.produced_qty}/{w.qty}"

	step("9. Manufacture Stock Entry (7 produced)", _mfg)

	def _dn_si():
		run_delivery_and_invoice(scio_name=ctx["scio"])
		scio = frappe.get_doc("Subcontracting Inward Order", ctx["scio"])
		dn = frappe.db.get_value(
			"Delivery Note",
			{"subcontracting_inward_order": ctx["scio"], "docstatus": 1},
			"name",
		)
		si_rows = frappe.db.sql(
			"SELECT si.name FROM `tabSales Invoice` si "
			"JOIN `tabSales Invoice Item` sii ON sii.parent=si.name "
			"WHERE sii.sales_order=%s AND si.docstatus=1",
			(ctx["so"],),
		)
		delivered = scio.items[0].delivered_qty
		assert dn, "DN not created"
		assert si_rows, "SI not created"
		assert delivered == 7, f"expected delivered_qty=7 got {delivered}"
		ctx["dn"] = dn
		ctx["si"] = si_rows[0][0]
		return f"DN={dn}  SI={si_rows[0][0]}  SCIO.delivered_qty={delivered}"

	step("10. DN + SI + SCIO.delivered_qty updated via doc_events", _dn_si)

	print("RESULTS_JSON_BEGIN")
	print(json.dumps({"results": results, "ctx": ctx}, indent=2, default=str))
	print("RESULTS_JSON_END")
