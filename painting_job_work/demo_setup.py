"""Seed data for exercising the painting-job-work flow end-to-end.

Idempotent: safe to re-run. Creates one Customer, three Items (service,
customer-provided raw, finished good), a regular BOM for the finished good,
and a Subcontracting BOM linking the three.

Run with:
    bench --site painting.localhost execute \
        painting_job_work.demo_setup.create_demo_data
"""

import frappe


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
