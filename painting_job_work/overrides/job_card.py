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
	op = frappe.db.get_value(
		"Operation",
		doc.operation,
		["painting_stage", "default_paint_item", "default_paint_warehouse", "default_dry_time_hours"],
		as_dict=True,
	)
	if not op or not op.painting_stage:
		return

	doc.painting_stage = op.painting_stage
	if not doc.get("paint_item"):
		doc.paint_item = op.default_paint_item
	if not doc.get("paint_warehouse"):
		doc.paint_warehouse = op.default_paint_warehouse
	if not doc.get("dry_time_hours"):
		doc.dry_time_hours = op.default_dry_time_hours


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
