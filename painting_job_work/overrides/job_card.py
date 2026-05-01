"""Multi-stage painting Job Card extensions.

Pulls stage config from the Operation master onto each Job Card,
enforces dry-time gating between stages within a Work Order, and
auto-creates a Material Issue Stock Entry when a stage is marked
Completed (consuming the paint item).

Stage order: Primer -> Base -> Topcoat. Base/Topcoat cannot start until
the previous stage's `dry_until` has passed.
"""

import frappe
from frappe import _
from frappe.utils import flt, now_datetime, add_to_date, get_datetime


STAGE_ORDER = ["Primer", "Base", "Topcoat"]
PREV_STAGE = {"Base": "Primer", "Topcoat": "Base"}


def validate(doc, method=None):
	_apply_stage_defaults(doc)
	_check_prior_stage_dry(doc)


def on_submit(doc, method=None):
	_maybe_consume_paint(doc)


def on_update_after_submit(doc, method=None):
	_maybe_consume_paint(doc)


def _maybe_consume_paint(doc):
	if not doc.get("painting_stage"):
		return
	if doc.status != "Completed":
		return
	if doc.get("paint_consumption_se"):
		return  # already consumed
	if flt(doc.get("paint_qty")) <= 0:
		return

	se_name = _create_paint_consumption(doc)
	frappe.db.set_value("Job Card", doc.name, "paint_consumption_se", se_name)
	dry_until = add_to_date(now_datetime(), hours=flt(doc.get("dry_time_hours") or 0))
	frappe.db.set_value("Job Card", doc.name, "dry_until", dry_until)


def on_cancel(doc, method=None):
	se_name = doc.get("paint_consumption_se")
	if not se_name:
		return
	se_status = frappe.db.get_value("Stock Entry", se_name, "docstatus")
	if se_status == 1:
		se = frappe.get_doc("Stock Entry", se_name)
		se.cancel()


def _apply_stage_defaults(doc):
	if not doc.get("operation"):
		return
	# Only initialize once — once painting_stage is set, respect whatever
	# the user (or caller) has put in dry_time_hours / paint_qty etc.
	# A blanket re-apply overwrites a legitimate 0 (Python falsy) with the
	# Operation's default, which would silently break dry-time gating.
	if doc.get("painting_stage"):
		return
	op = frappe.db.get_value(
		"Operation",
		doc.operation,
		["painting_stage", "default_paint_item", "default_paint_warehouse", "default_dry_time_hours"],
		as_dict=True,
	)
	if not op or not op.painting_stage:
		return

	doc.painting_stage = op.painting_stage
	doc.paint_item = op.default_paint_item
	doc.paint_warehouse = op.default_paint_warehouse
	doc.dry_time_hours = op.default_dry_time_hours

	# Pull per-FG paint specs from the production Item (if set). These
	# override the Operation's defaults — the Item is the authoritative
	# source for color-specific dry time and per-unit paint quantity.
	fg_item = _fg_item_for_jc(doc)
	if not fg_item:
		return
	specs = frappe.db.get_value(
		"Item",
		fg_item,
		["dry_time_hours_per_coat", "paint_qty_per_unit"],
		as_dict=True,
	)
	if not specs:
		return
	# `is not None` (not truthiness): 0 is a legitimate dry-time value —
	# e.g. fast-cure paint or demo overrides — and must not fall back to
	# the Operation default.
	if specs.dry_time_hours_per_coat is not None:
		doc.dry_time_hours = specs.dry_time_hours_per_coat
	wo_qty = flt(frappe.db.get_value("Work Order", doc.work_order, "qty")) if doc.get("work_order") else 0
	if specs.paint_qty_per_unit and wo_qty and not flt(doc.get("paint_qty")):
		doc.paint_qty = flt(specs.paint_qty_per_unit) * wo_qty


def _fg_item_for_jc(doc):
	if not doc.get("work_order"):
		return None
	return frappe.db.get_value("Work Order", doc.work_order, "production_item")


def _check_prior_stage_dry(doc):
	stage = doc.get("painting_stage")
	if stage not in PREV_STAGE:
		return
	if not doc.get("work_order"):
		return
	# Only gate when the JC is being started or progressed; allow creation
	# in Open state so all stage cards can exist concurrently on the WO.
	if doc.get("status") in (None, "", "Open"):
		return

	prev_stage = PREV_STAGE[stage]
	prev = frappe.db.sql(
		"""
		SELECT jc.name, jc.dry_until, jc.status
		FROM `tabJob Card` jc
		WHERE jc.work_order = %(wo)s
		  AND jc.painting_stage = %(stage)s
		  AND jc.docstatus < 2
		ORDER BY jc.creation DESC
		LIMIT 1
		""",
		{"wo": doc.work_order, "stage": prev_stage},
		as_dict=True,
	)
	if not prev:
		frappe.throw(
			_("Cannot start {0} stage — previous stage {1} has no Job Card on this Work Order.").format(stage, prev_stage)
		)
	prev_jc = prev[0]
	if prev_jc.status != "Completed":
		frappe.throw(
			_("Cannot start {0} stage — previous stage {1} ({2}) is not Completed.").format(
				stage, prev_stage, prev_jc.name
			)
		)
	if prev_jc.dry_until and get_datetime(prev_jc.dry_until) > now_datetime():
		frappe.throw(
			_("Cannot start {0} stage — {1} drying until {2}.").format(stage, prev_stage, prev_jc.dry_until)
		)


def _create_paint_consumption(doc):
	if not doc.paint_item:
		frappe.throw(_("Job Card {0}: Paint Item is required to record consumption.").format(doc.name))
	if not doc.paint_warehouse:
		frappe.throw(_("Job Card {0}: Paint Warehouse is required to record consumption.").format(doc.name))

	se = frappe.get_doc({
		"doctype": "Stock Entry",
		"stock_entry_type": "Material Issue",
		"company": doc.company,
		"remarks": _("Paint consumption: {0} stage from Job Card {1}").format(
			doc.painting_stage, doc.name
		),
		"items": [
			{
				"item_code": doc.paint_item,
				"qty": flt(doc.paint_qty),
				"s_warehouse": doc.paint_warehouse,
				"uom": frappe.db.get_value("Item", doc.paint_item, "stock_uom"),
				"allow_zero_valuation_rate": 1,
			}
		],
	})
	se.insert(ignore_permissions=True)
	se.submit()
	return se.name
