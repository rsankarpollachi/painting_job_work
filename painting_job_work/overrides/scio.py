"""Pre-populate painting-flow defaults on a new Subcontracting Inward Order.

Triggered by `before_insert` so it runs no matter how the SCIO was created
— the native ERPNext "Create > Subcontracting Inward Order" button on a
submitted Sales Order, an API call, or the demo driver. Result: ops sees
a draft SCIO already wired to the right customer warehouse and delivery
warehouse, ready to review and submit.
"""

import frappe


def before_insert(doc, method=None):
	_fill_customer_warehouse(doc)
	_fill_delivery_warehouse(doc)


def _fill_customer_warehouse(doc):
	if doc.get("customer_warehouse") or not doc.get("customer"):
		return
	wh = frappe.db.get_value(
		"Warehouse",
		{
			"customer": doc.customer,
			"company": doc.company,
			"disabled": 0,
			"is_rejected_warehouse": 0,
			"is_group": 0,
		},
		"name",
	)
	if wh:
		doc.customer_warehouse = wh


def _fill_delivery_warehouse(doc):
	if doc.get("set_delivery_warehouse"):
		target = doc.set_delivery_warehouse
	else:
		target = frappe.db.get_value(
			"Warehouse",
			{
				"warehouse_name": "Finished Goods",
				"company": doc.company,
				"disabled": 0,
				"is_group": 0,
			},
			"name",
		)
		if target:
			doc.set_delivery_warehouse = target

	if not target:
		return

	for item in doc.get("items") or []:
		if not item.get("delivery_warehouse"):
			item.delivery_warehouse = target
