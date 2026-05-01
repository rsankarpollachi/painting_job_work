"""Hook Delivery Note submit/cancel to update Subcontracting Inward Order.

When a DN carries `subcontracting_inward_order` on the parent (and
`scio_detail` on each item row), its submission should bump the matching
SCIO item's `delivered_qty` and refresh the SCIO status. Cancel reverses
the same movement.

This closes a gap in ERPNext's stock-inward-subcontracting flow: the
upstream controller only updates SCIO delivered_qty from a
"Subcontracting Delivery" Stock Entry, but our domain uses a Delivery
Note (needed as an e-way bill document for every outbound movement).
"""

import frappe
from frappe.utils import flt


def on_submit(doc, method=None):
	_apply(doc, sign=+1)


def on_cancel(doc, method=None):
	_apply(doc, sign=-1)


def _apply(dn, sign):
	if not dn.get("subcontracting_inward_order"):
		return

	touched_scios = set()
	for item in dn.get("items") or []:
		scio_item_name = item.get("scio_detail")
		if not scio_item_name:
			continue
		current = flt(
			frappe.db.get_value(
				"Subcontracting Inward Order Item", scio_item_name, "delivered_qty"
			)
		)
		frappe.db.set_value(
			"Subcontracting Inward Order Item",
			scio_item_name,
			"delivered_qty",
			current + sign * flt(item.qty),
		)
		touched_scios.add(dn.subcontracting_inward_order)

	for scio_name in touched_scios:
		scio = frappe.get_doc("Subcontracting Inward Order", scio_name)
		scio.update_status()
