"""Custom Field definitions for painting_job_work.

Created on install and via a migration patch so fresh sites and existing
sites both end up with the same schema.
"""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


CUSTOM_FIELDS = {
	"Delivery Note": [
		{
			"fieldname": "subcontracting_inward_order",
			"label": "Subcontracting Inward Order",
			"fieldtype": "Link",
			"options": "Subcontracting Inward Order",
			"insert_after": "customer",
			"read_only": 1,
			"print_hide": 1,
		},
	],
	"Delivery Note Item": [
		{
			"fieldname": "scio_detail",
			"label": "SCIO Item Reference",
			"fieldtype": "Data",
			"insert_after": "against_sales_order",
			"read_only": 1,
			"print_hide": 1,
			"no_copy": 1,
		},
	],
}


def install_custom_fields():
	create_custom_fields(CUSTOM_FIELDS, update=True)
