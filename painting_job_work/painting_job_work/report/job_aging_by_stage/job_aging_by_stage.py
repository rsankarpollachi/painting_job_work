"""Job Aging By Stage — current painting Job Cards with time-in-stage.

One row per painting Job Card (painting_stage in Primer/Base/Topcoat).
Aging anchors at the most recent state-change timestamp we can identify:
- Completed JCs: `actual_end_date` if set, else `modified`
- In-progress JCs: `actual_start_date` if set, else `modified`
- Open JCs: `creation`

`dry_remaining_h` shows hours left on the post-stage cure (Completed +
dry_until in the future); negative or null means the gate has cleared.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = _columns()
	data = _rows(filters)
	return columns, data


def _columns():
	return [
		{"fieldname": "name", "label": _("Job Card"), "fieldtype": "Link", "options": "Job Card", "width": 140},
		{"fieldname": "work_order", "label": _("Work Order"), "fieldtype": "Link", "options": "Work Order", "width": 140},
		{"fieldname": "production_item", "label": _("FG Item"), "fieldtype": "Link", "options": "Item", "width": 160},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 160},
		{"fieldname": "painting_stage", "label": _("Stage"), "fieldtype": "Data", "width": 90},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{"fieldname": "for_quantity", "label": _("Qty"), "fieldtype": "Float", "width": 80, "precision": 2},
		{"fieldname": "anchor_at", "label": _("Last State Change"), "fieldtype": "Datetime", "width": 160},
		{"fieldname": "age_h", "label": _("Age (h)"), "fieldtype": "Float", "width": 90, "precision": 2},
		{"fieldname": "dry_until", "label": _("Dry Until"), "fieldtype": "Datetime", "width": 160},
		{"fieldname": "dry_remaining_h", "label": _("Dry Remaining (h)"), "fieldtype": "Float", "width": 130, "precision": 2},
		{"fieldname": "paint_item", "label": _("Paint"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "paint_qty", "label": _("Paint Qty"), "fieldtype": "Float", "width": 100, "precision": 3},
		{"fieldname": "paint_consumption_se", "label": _("Consumption SE"), "fieldtype": "Link", "options": "Stock Entry", "width": 160},
	]


def _rows(filters):
	conditions = ["jc.painting_stage IN ('Primer','Base','Topcoat')", "jc.docstatus < 2"]
	params = {}

	if filters.get("work_order"):
		conditions.append("jc.work_order = %(work_order)s")
		params["work_order"] = filters.work_order
	if filters.get("painting_stage"):
		conditions.append("jc.painting_stage = %(painting_stage)s")
		params["painting_stage"] = filters.painting_stage
	if filters.get("status"):
		conditions.append("jc.status = %(status)s")
		params["status"] = filters.status
	if filters.get("customer"):
		conditions.append("COALESCE(scio.customer, so.customer) = %(customer)s")
		params["customer"] = filters.customer
	if filters.get("from_date"):
		conditions.append("jc.creation >= %(from_date)s")
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("jc.creation <= %(to_date)s")
		params["to_date"] = filters.to_date

	where = " AND ".join(conditions)
	rows = frappe.db.sql(
		f"""
		SELECT
			jc.name, jc.work_order, jc.painting_stage, jc.status,
			jc.for_quantity, jc.creation, jc.modified,
			jc.actual_start_date, jc.actual_end_date,
			jc.dry_until, jc.paint_item, jc.paint_qty,
			jc.paint_consumption_se,
			wo.production_item,
			COALESCE(scio.customer, so.customer) AS customer
		FROM `tabJob Card` jc
		LEFT JOIN `tabWork Order` wo ON wo.name = jc.work_order
		LEFT JOIN `tabSales Order` so ON so.name = wo.sales_order
		LEFT JOIN `tabSubcontracting Inward Order` scio ON scio.name = wo.subcontracting_inward_order
		WHERE {where}
		ORDER BY jc.work_order, FIELD(jc.painting_stage, 'Primer', 'Base', 'Topcoat')
		""",
		params,
		as_dict=True,
	)

	now = now_datetime()
	for r in rows:
		anchor = _anchor_for(r)
		r["anchor_at"] = anchor
		r["age_h"] = round((now - anchor).total_seconds() / 3600.0, 2) if anchor else None
		if r.get("dry_until"):
			delta = (get_datetime(r.dry_until) - now).total_seconds() / 3600.0
			r["dry_remaining_h"] = round(delta, 2)
		else:
			r["dry_remaining_h"] = None
		r["paint_qty"] = flt(r.get("paint_qty"))
	return rows


def _anchor_for(r):
	if r.status == "Completed" and r.get("actual_end_date"):
		return get_datetime(r.actual_end_date)
	if r.status in ("Work In Progress", "On Hold") and r.get("actual_start_date"):
		return get_datetime(r.actual_start_date)
	if r.status == "Open":
		return get_datetime(r.creation)
	return get_datetime(r.modified or r.creation)
