"""Smoke test for Painting Customer Onboarding + Painting Product Setup.

Run: bench --site painting-fresh.localhost execute painting_job_work.tests.wizard_smoke.run
"""

import traceback

import frappe


def _cleanup(doctype, filters):
	for n in frappe.get_all(doctype, filters=filters, pluck="name"):
		try:
			d = frappe.get_doc(doctype, n)
			if getattr(d, "docstatus", 0) == 1:
				d.cancel()
			frappe.delete_doc(doctype, n, force=1, ignore_permissions=True, delete_permanently=True)
		except Exception as exc:
			print(f"  cleanup skip {doctype} {n}: {exc}")


def run():
	# Clean slate
	_cleanup("Painting Customer Onboarding", {"customer_name": ["like", "Wiz %"]})
	_cleanup("Customer", {"customer_name": ["like", "Wiz %"]})
	_cleanup("Warehouse", {"warehouse_name": ["like", "Wiz %"]})
	_cleanup("Painting Product Setup", {"product_label": ["like", "Wiz %"]})
	_cleanup("Item", {"item_code": ["like", "WIZ-%"]})
	frappe.db.commit()

	results = []

	# ----- Customer Onboarding -----
	try:
		pco = frappe.get_doc({
			"doctype": "Painting Customer Onboarding",
			"customer_name": "Wiz Test Co",
			"customer_type": "Company",
			"tax_id": "29ABCDE1234F1Z5",
			"contact_first_name": "Priya",
			"contact_email": "priya@wiztest.com",
			"contact_mobile": "+91-9876543210",
			"address_line_1": "123 Paint Street",
			"city": "Bangalore",
			"country": "India",
		}).insert(ignore_permissions=True)
		pco.submit()
		frappe.db.commit()
		pco.reload()
		if pco.status == "Completed" and pco.customer and pco.customer_warehouse:
			results.append(("pco_submit", "PASS", f"{pco.name} -> customer={pco.customer} wh={pco.customer_warehouse} contact={pco.contact} addr={pco.address}"))
		else:
			results.append(("pco_submit", "FAIL", f"status={pco.status} customer={pco.customer} wh={pco.customer_warehouse}"))
	except Exception as exc:
		results.append(("pco_submit", "FAIL", f"{exc}\n{traceback.format_exc()}"))
		frappe.db.rollback()
		for step, status, detail in results:
			print(f"{status}  {step}  -> {detail}")
		return results

	# Revert
	try:
		pco.cancel()
		frappe.db.commit()
		pco.reload()
		customer_gone = not frappe.db.exists("Customer", "Wiz Test Co")
		wh_gone = not frappe.db.exists("Warehouse", pco.customer_warehouse) if pco.customer_warehouse else True
		if pco.status == "Reverted" and customer_gone and wh_gone:
			results.append(("pco_revert", "PASS", f"customer/warehouse deleted; status={pco.status}"))
		else:
			results.append(("pco_revert", "FAIL", f"status={pco.status} customer_gone={customer_gone} wh_gone={wh_gone}"))
	except Exception as exc:
		results.append(("pco_revert", "FAIL", f"{exc}\n{traceback.format_exc()}"))
		frappe.db.rollback()

	# ----- Product Setup -----
	# Ensure paint items exist
	for code in ("PAINT-PRIMER", "PAINT-BASE", "PAINT-TOPCOAT"):
		if not frappe.db.exists("Item", code):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": code,
				"item_name": code,
				"item_group": "Raw Material",
				"stock_uom": "Litre",
				"is_stock_item": 1,
			}).insert(ignore_permissions=True)
	# Ensure a customer exists
	cust_name = "Wiz Setup Customer"
	if not frappe.db.exists("Customer", cust_name):
		leaf_cg = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
		leaf_tr = frappe.db.get_value("Territory", {"is_group": 0}, "name")
		frappe.get_doc({
			"doctype": "Customer",
			"customer_name": cust_name,
			"customer_group": leaf_cg,
			"territory": leaf_tr,
		}).insert(ignore_permissions=True)
	frappe.db.commit()

	try:
		pps = frappe.get_doc({
			"doctype": "Painting Product Setup",
			"product_label": "Wiz Oak Chair",
			"customer": cust_name,
			"base_rate": 750,
			"min_qty": 5,
			"raw_item_code": "WIZ-OAK-RAW",
			"fg_item_code": "WIZ-OAK-PAINTED",
			"service_item_code": "WIZ-OAK-PAINT-SVC",
			"uom": "Nos",
			"stock_uom": "Nos",
			"paint_color": "RAL 7016 Anthracite",
			"finish": "Matte",
			"requires_primer": 1,
			"coats_required": 3,
			"paint_qty_per_unit": 0.4,
			"dry_time_hours_per_coat": 0,
			"primer_item": "PAINT-PRIMER",
			"base_coat_item": "PAINT-BASE",
			"topcoat_item": "PAINT-TOPCOAT",
			"workstation": "Paint Booth" if frappe.db.exists("Workstation", "Paint Booth") else None,
		}).insert(ignore_permissions=True)
		pps.submit()
		frappe.db.commit()
		pps.reload()
		if pps.status == "Completed" and pps.raw_item and pps.fg_item and pps.service_item and pps.bom and pps.subcontracting_bom:
			results.append(("pps_submit", "PASS", f"{pps.name} -> raw={pps.raw_item} fg={pps.fg_item} svc={pps.service_item} bom={pps.bom} scbom={pps.subcontracting_bom}"))
		else:
			results.append(("pps_submit", "FAIL", f"status={pps.status} ids={pps.raw_item}/{pps.fg_item}/{pps.service_item}/{pps.bom}/{pps.subcontracting_bom}"))
	except Exception as exc:
		results.append(("pps_submit", "FAIL", f"{exc}\n{traceback.format_exc()}"))
		frappe.db.rollback()
		for step, status, detail in results:
			print(f"{status}  {step}  -> {detail}")
		return results

	try:
		pps.cancel()
		frappe.db.commit()
		pps.reload()
		raw_gone = not frappe.db.exists("Item", "WIZ-OAK-RAW")
		fg_gone = not frappe.db.exists("Item", "WIZ-OAK-PAINTED")
		svc_gone = not frappe.db.exists("Item", "WIZ-OAK-PAINT-SVC")
		bom_gone = not frappe.db.exists("BOM", pps.bom)
		if pps.status == "Reverted" and raw_gone and fg_gone and svc_gone and bom_gone:
			results.append(("pps_revert", "PASS", "items/BOM deleted"))
		else:
			results.append(("pps_revert", "FAIL", f"status={pps.status} raw_gone={raw_gone} fg_gone={fg_gone} svc_gone={svc_gone} bom_gone={bom_gone}"))
	except Exception as exc:
		results.append(("pps_revert", "FAIL", f"{exc}\n{traceback.format_exc()}"))
		frappe.db.rollback()

	for step, status, detail in results:
		print(f"{status}  {step}  -> {detail}")
	failed = [r for r in results if r[1] != "PASS"]
	if failed:
		raise SystemExit(1)
	return results
