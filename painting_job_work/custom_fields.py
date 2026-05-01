"""Custom Field definitions for painting_job_work.

Created on install and via a migration patch so fresh sites and existing
sites both end up with the same schema.
"""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


CUSTOM_FIELDS = {
	"Item": [
		{
			"fieldname": "painting_section",
			"label": "Painting Specs",
			"fieldtype": "Section Break",
			"insert_after": "is_sub_contracted_item",
			"depends_on": "eval:doc.is_sub_contracted_item",
			"collapsible": 1,
		},
		{
			"fieldname": "paint_color",
			"label": "Paint Color / RAL Code",
			"fieldtype": "Data",
			"insert_after": "painting_section",
		},
		{
			"fieldname": "paint_finish",
			"label": "Finish",
			"fieldtype": "Select",
			"options": "\nGloss\nMatte\nSatin\nTextured",
			"insert_after": "paint_color",
			"default": "Gloss",
		},
		{
			"fieldname": "requires_primer",
			"label": "Requires Primer",
			"fieldtype": "Check",
			"insert_after": "paint_finish",
			"default": "1",
		},
		{
			"fieldname": "painting_col_break",
			"fieldtype": "Column Break",
			"insert_after": "requires_primer",
		},
		{
			"fieldname": "coats_required",
			"label": "Coats Required",
			"fieldtype": "Int",
			"insert_after": "painting_col_break",
			"default": "3",
			"description": "Total coats including primer (default 3 = primer + base + topcoat).",
		},
		{
			"fieldname": "paint_qty_per_unit",
			"label": "Paint Qty per Unit (per coat)",
			"fieldtype": "Float",
			"insert_after": "coats_required",
			"description": "Litres of paint consumed per finished unit, per stage. Job Card pre-fills paint_qty as this × WO qty.",
		},
		{
			"fieldname": "dry_time_hours_per_coat",
			"label": "Dry Time per Coat (Hours)",
			"fieldtype": "Float",
			"insert_after": "paint_qty_per_unit",
			"description": "Overrides Operation default on the Job Card if set.",
		},
		{
			"fieldname": "paint_notes",
			"label": "Painting Notes",
			"fieldtype": "Small Text",
			"insert_after": "dry_time_hours_per_coat",
		},
		{
			"fieldname": "min_painting_qty",
			"label": "Minimum Painting Qty (per Quotation)",
			"fieldtype": "Float",
			"insert_after": "paint_notes",
			"description": "Lower bound enforced on Quotation when Painting Settings → 'Enforce Minimum Painting Qty' is on. Blank means no item-specific minimum (falls back to Painting Settings default).",
		},
	],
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
		{
			"fieldname": "painting_photos_section",
			"label": "Painting Photos",
			"fieldtype": "Section Break",
			"insert_after": "more_info",
			"collapsible": 1,
		},
		{
			"fieldname": "before_photo",
			"label": "Before Photo",
			"fieldtype": "Attach Image",
			"insert_after": "painting_photos_section",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "painting_photos_col_break",
			"fieldtype": "Column Break",
			"insert_after": "before_photo",
		},
		{
			"fieldname": "after_photo",
			"label": "After Photo",
			"fieldtype": "Attach Image",
			"insert_after": "painting_photos_col_break",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "painting_photo_notes",
			"label": "Photo Notes",
			"fieldtype": "Small Text",
			"insert_after": "after_photo",
			"allow_on_submit": 1,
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
