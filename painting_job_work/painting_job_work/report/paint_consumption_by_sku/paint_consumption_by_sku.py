"""Paint Consumption By SKU — paint usage from painting Job Cards.

Aggregates Material Issue Stock Entries created by `_create_paint_consumption`
on Job Card completion (linked back via Job Card.paint_consumption_se).
Default grouping: paint Item × stage. Use the Group By filter to switch
to FG Item or Customer breakdowns.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = _columns(filters)
	data = _rows(filters)
	return columns, data


def _columns(filters):
	cols = [
		{"fieldname": "paint_item", "label": _("Paint Item"), "fieldtype": "Link", "options": "Item", "width": 160},
		{"fieldname": "paint_item_name", "label": _("Paint Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "painting_stage", "label": _("Stage"), "fieldtype": "Data", "width": 90},
	]
	if filters.get("group_by") == "FG Item":
		cols.append({"fieldname": "fg_item", "label": _("FG Item"), "fieldtype": "Link", "options": "Item", "width": 160})
	if filters.get("group_by") == "Customer":
		cols.append({"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 160})
	cols += [
		{"fieldname": "qty", "label": _("Qty Consumed"), "fieldtype": "Float", "width": 130, "precision": 3},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Link", "options": "UOM", "width": 80},
		{"fieldname": "value", "label": _("Stock Value"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "jc_count", "label": _("# JCs"), "fieldtype": "Int", "width": 80},
		{"fieldname": "se_count", "label": _("# SEs"), "fieldtype": "Int", "width": 80},
	]
	return cols


def _rows(filters):
	conditions = [
		"jc.painting_stage IN ('Primer','Base','Topcoat')",
		"jc.paint_consumption_se IS NOT NULL",
		"jc.docstatus < 2",
		"se.docstatus = 1",
	]
	params = {}
	if filters.get("from_date"):
		conditions.append("se.posting_date >= %(from_date)s")
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("se.posting_date <= %(to_date)s")
		params["to_date"] = filters.to_date
	if filters.get("paint_item"):
		conditions.append("sed.item_code = %(paint_item)s")
		params["paint_item"] = filters.paint_item
	if filters.get("painting_stage"):
		conditions.append("jc.painting_stage = %(painting_stage)s")
		params["painting_stage"] = filters.painting_stage
	if filters.get("fg_item"):
		conditions.append("wo.production_item = %(fg_item)s")
		params["fg_item"] = filters.fg_item
	if filters.get("customer"):
		conditions.append("COALESCE(scio.customer, so.customer) = %(customer)s")
		params["customer"] = filters.customer

	group_cols = ["sed.item_code", "jc.painting_stage", "sed.uom"]
	select_extra = ""
	if filters.get("group_by") == "FG Item":
		group_cols.append("wo.production_item")
		select_extra = ", wo.production_item AS fg_item"
	elif filters.get("group_by") == "Customer":
		group_cols.append("COALESCE(scio.customer, so.customer)")
		select_extra = ", COALESCE(scio.customer, so.customer) AS customer"

	where = " AND ".join(conditions)
	group_by = ", ".join(group_cols)

	rows = frappe.db.sql(
		f"""
		SELECT
			sed.item_code AS paint_item,
			sed.item_name AS paint_item_name,
			jc.painting_stage AS painting_stage,
			sed.uom AS uom,
			SUM(sed.qty) AS qty,
			SUM(sed.amount) AS value,
			COUNT(DISTINCT jc.name) AS jc_count,
			COUNT(DISTINCT se.name) AS se_count
			{select_extra}
		FROM `tabJob Card` jc
		JOIN `tabStock Entry` se ON se.name = jc.paint_consumption_se
		JOIN `tabStock Entry Detail` sed ON sed.parent = se.name
		LEFT JOIN `tabWork Order` wo ON wo.name = jc.work_order
		LEFT JOIN `tabSales Order` so ON so.name = wo.sales_order
		LEFT JOIN `tabSubcontracting Inward Order` scio ON scio.name = wo.subcontracting_inward_order
		WHERE {where}
		GROUP BY {group_by}
		ORDER BY paint_item, painting_stage
		""",
		params,
		as_dict=True,
	)

	for r in rows:
		r["qty"] = flt(r.get("qty"))
		r["value"] = flt(r.get("value"))
	return rows
