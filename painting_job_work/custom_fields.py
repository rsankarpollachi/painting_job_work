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
	"Operation": [
		{
			"fieldname": "painting_section",
			"label": "Painting",
			"fieldtype": "Section Break",
			"insert_after": "description",
		},
		{
			"fieldname": "painting_stage",
			"label": "Painting Stage",
			"fieldtype": "Select",
			"options": "\nPrimer\nBase\nTopcoat",
			"insert_after": "painting_section",
			"description": "Marks this operation as a painting stage; gates next stages by dry time.",
		},
		{
			"fieldname": "default_paint_item",
			"label": "Default Paint Item",
			"fieldtype": "Link",
			"options": "Item",
			"insert_after": "painting_stage",
			"depends_on": "painting_stage",
		},
		{
			"fieldname": "default_paint_warehouse",
			"label": "Default Paint Warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
			"insert_after": "default_paint_item",
			"depends_on": "painting_stage",
		},
		{
			"fieldname": "default_dry_time_hours",
			"label": "Default Dry Time (Hours)",
			"fieldtype": "Float",
			"insert_after": "default_paint_warehouse",
			"depends_on": "painting_stage",
			"default": "4",
		},
	],
	"Job Card": [
		{
			"fieldname": "painting_section",
			"label": "Painting",
			"fieldtype": "Section Break",
			"insert_after": "operation",
			"collapsible": 1,
		},
		{
			"fieldname": "painting_stage",
			"label": "Painting Stage",
			"fieldtype": "Select",
			"options": "\nPrimer\nBase\nTopcoat",
			"insert_after": "painting_section",
			"read_only": 1,
		},
		{
			"fieldname": "paint_item",
			"label": "Paint Item",
			"fieldtype": "Link",
			"options": "Item",
			"insert_after": "painting_stage",
			"depends_on": "painting_stage",
		},
		{
			"fieldname": "paint_warehouse",
			"label": "Paint Warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
			"insert_after": "paint_item",
			"depends_on": "painting_stage",
		},
		{
			"fieldname": "paint_qty",
			"label": "Paint Used Qty",
			"fieldtype": "Float",
			"insert_after": "paint_warehouse",
			"depends_on": "painting_stage",
			"allow_on_submit": 1,
			"description": "Set on completion. Material Issue is auto-created when status becomes Completed.",
		},
		{
			"fieldname": "painting_col_break",
			"fieldtype": "Column Break",
			"insert_after": "paint_qty",
		},
		{
			"fieldname": "dry_time_hours",
			"label": "Dry Time (Hours)",
			"fieldtype": "Float",
			"insert_after": "painting_col_break",
			"depends_on": "painting_stage",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "dry_until",
			"label": "Dry Until",
			"fieldtype": "Datetime",
			"insert_after": "dry_time_hours",
			"read_only": 1,
			"depends_on": "painting_stage",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "paint_consumption_se",
			"label": "Paint Consumption Stock Entry",
			"fieldtype": "Link",
			"options": "Stock Entry",
			"insert_after": "dry_until",
			"read_only": 1,
			"depends_on": "painting_stage",
			"allow_on_submit": 1,
		},
	],
}


def install_custom_fields():
	create_custom_fields(CUSTOM_FIELDS, update=True)
