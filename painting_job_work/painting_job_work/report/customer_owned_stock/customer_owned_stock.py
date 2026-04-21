"""Customer Owned Stock — tree report showing on-hand stock held in
customer-linked warehouses.

Rows are nested Customer → Warehouse → Item. Tree mode gives native
expand/collapse; `link` formatters on qty columns drill into the Stock
Ledger and Stock Reservation Entry list filtered to the row.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = _get_columns()
	data = _get_data(filters)
	return columns, data, None, None, None, 1  # last arg skips total row (tree has its own aggregates)


def _get_columns():
	return [
		{
			"fieldname": "id",
			"label": _("ID"),
			"fieldtype": "Data",
			"hidden": 1,
		},
		{
			"fieldname": "parent_id",
			"label": _("Parent"),
			"fieldtype": "Data",
			"hidden": 1,
		},
		{
			"fieldname": "label",
			"label": _("Customer / Warehouse / Item"),
			"fieldtype": "Data",
			"width": 320,
		},
		{
			"fieldname": "item_name",
			"label": _("Item Name"),
			"fieldtype": "Data",
			"width": 220,
		},
		{
			"fieldname": "actual_qty",
			"label": _("Actual Qty"),
			"fieldtype": "Float",
			"width": 110,
			"precision": 2,
		},
		{
			"fieldname": "reserved_qty",
			"label": _("Reserved Qty"),
			"fieldtype": "Float",
			"width": 120,
			"precision": 2,
		},
		{
			"fieldname": "available_qty",
			"label": _("Available Qty"),
			"fieldtype": "Float",
			"width": 120,
			"precision": 2,
		},
		{
			"fieldname": "projected_qty",
			"label": _("Projected Qty"),
			"fieldtype": "Float",
			"width": 120,
			"precision": 2,
		},
		{
			"fieldname": "stock_uom",
			"label": _("UOM"),
			"fieldtype": "Link",
			"options": "UOM",
			"width": 90,
		},
		{
			"fieldname": "valuation_rate",
			"label": _("Valuation Rate"),
			"fieldtype": "Currency",
			"width": 120,
		},
		{
			"fieldname": "stock_value",
			"label": _("Stock Value"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "indent",
			"label": _("Indent"),
			"fieldtype": "Int",
			"hidden": 1,
		},
	]


def _get_data(filters):
	conditions = ["w.customer IS NOT NULL", "w.customer != ''", "w.disabled = 0"]
	params = {}

	if filters.get("customer"):
		conditions.append("w.customer = %(customer)s")
		params["customer"] = filters.customer
	if filters.get("warehouse"):
		conditions.append("b.warehouse = %(warehouse)s")
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions.append("b.item_code = %(item_code)s")
		params["item_code"] = filters.item_code
	if filters.get("company"):
		conditions.append("w.company = %(company)s")
		params["company"] = filters.company
	if not filters.get("show_zero_qty"):
		conditions.append("b.actual_qty != 0")

	where = " AND ".join(conditions)

	rows = frappe.db.sql(
		f"""
		SELECT
			w.customer AS customer,
			b.warehouse AS warehouse,
			b.item_code AS item_code,
			i.item_name AS item_name,
			i.stock_uom AS stock_uom,
			b.actual_qty AS actual_qty,
			b.reserved_qty AS reserved_qty,
			b.projected_qty AS projected_qty,
			b.valuation_rate AS valuation_rate,
			b.stock_value AS stock_value
		FROM `tabBin` b
		INNER JOIN `tabWarehouse` w ON w.name = b.warehouse
		INNER JOIN `tabItem` i ON i.name = b.item_code
		WHERE {where}
		ORDER BY w.customer, b.warehouse, b.item_code
		""",
		params,
		as_dict=True,
	)

	return _build_tree(rows)


def _build_tree(rows):
	tree = []
	by_customer = {}

	for r in rows:
		cust = r.customer
		wh = r.warehouse
		by_customer.setdefault(cust, {}).setdefault(wh, []).append(r)

	for cust, warehouses in by_customer.items():
		cust_id = f"CUST::{cust}"
		cust_totals = _zero_totals()
		cust_row = {
			"id": cust_id,
			"parent_id": None,
			"label": cust,
			"indent": 0,
			"customer": cust,
			"_is_group": True,
		}
		tree.append(cust_row)

		for wh, items in warehouses.items():
			wh_id = f"{cust_id}::{wh}"
			wh_totals = _zero_totals()
			wh_row = {
				"id": wh_id,
				"parent_id": cust_id,
				"label": wh,
				"indent": 1,
				"customer": cust,
				"warehouse": wh,
				"_is_group": True,
			}
			tree.append(wh_row)

			for it in items:
				_accumulate(wh_totals, it)
				tree.append({
					"id": f"{wh_id}::{it.item_code}",
					"parent_id": wh_id,
					"label": it.item_code,
					"item_name": it.item_name,
					"stock_uom": it.stock_uom,
					"actual_qty": flt(it.actual_qty),
					"reserved_qty": flt(it.reserved_qty),
					"available_qty": flt(it.actual_qty) - flt(it.reserved_qty),
					"projected_qty": flt(it.projected_qty),
					"valuation_rate": flt(it.valuation_rate),
					"stock_value": flt(it.stock_value),
					"indent": 2,
					"customer": cust,
					"warehouse": wh,
					"item_code": it.item_code,
				})

			_write_totals(wh_row, wh_totals)
			_accumulate_totals(cust_totals, wh_totals)

		_write_totals(cust_row, cust_totals)

	return tree


def _zero_totals():
	return {
		"actual_qty": 0.0,
		"reserved_qty": 0.0,
		"projected_qty": 0.0,
		"stock_value": 0.0,
	}


def _accumulate(totals, row):
	totals["actual_qty"] += flt(row.actual_qty)
	totals["reserved_qty"] += flt(row.reserved_qty)
	totals["projected_qty"] += flt(row.projected_qty)
	totals["stock_value"] += flt(row.stock_value)


def _accumulate_totals(dst, src):
	for k in dst:
		dst[k] += src[k]


def _write_totals(row, totals):
	row["actual_qty"] = totals["actual_qty"]
	row["reserved_qty"] = totals["reserved_qty"]
	row["available_qty"] = totals["actual_qty"] - totals["reserved_qty"]
	row["projected_qty"] = totals["projected_qty"]
	row["stock_value"] = totals["stock_value"]
