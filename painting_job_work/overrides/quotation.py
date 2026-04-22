"""Painting Quotation extensions: default T&Cs + min-qty enforcement.

Both behaviors are controlled by the `Painting Settings` single doctype.
Min-qty enforcement only fires when `enforce_min_qty` is on, and only
considers sub-contracted painting items (`is_sub_contracted_item=1`).
"""

import frappe
from frappe import _
from frappe.utils import flt


def before_insert(doc, method=None):
	_apply_default_terms(doc)


def validate(doc, method=None):
	_enforce_min_painting_qty(doc)


def _apply_default_terms(doc):
	if doc.get("tc_name") or doc.get("terms"):
		return
	default_terms = frappe.db.get_single_value("Painting Settings", "default_terms")
	if default_terms:
		doc.tc_name = default_terms
		doc.terms = frappe.db.get_value("Terms and Conditions", default_terms, "terms")
		return
	default_html = frappe.db.get_single_value("Painting Settings", "default_terms_html")
	if default_html:
		doc.terms = default_html


def _enforce_min_painting_qty(doc):
	if not frappe.db.get_single_value("Painting Settings", "enforce_min_qty"):
		return
	default_min = flt(frappe.db.get_single_value("Painting Settings", "default_min_painting_qty"))

	violations = []
	for row in doc.get("items") or []:
		specs = frappe.db.get_value(
			"Item",
			row.item_code,
			["is_sub_contracted_item", "min_painting_qty"],
			as_dict=True,
		)
		if not specs or not specs.is_sub_contracted_item:
			continue
		threshold = flt(specs.min_painting_qty) or default_min
		if not threshold:
			continue
		if flt(row.qty) < threshold:
			violations.append((row.idx, row.item_code, flt(row.qty), threshold))

	if violations:
		lines = [
			_("Row {0}: {1} qty {2} is below minimum painting qty {3}").format(*v)
			for v in violations
		]
		frappe.throw(
			_("Minimum painting qty not met:") + "<br>" + "<br>".join(lines),
			title=_("Painting Quotation"),
		)
