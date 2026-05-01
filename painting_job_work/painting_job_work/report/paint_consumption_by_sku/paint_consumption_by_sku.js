frappe.query_reports["Paint Consumption By SKU"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{ fieldname: "paint_item", label: __("Paint Item"), fieldtype: "Link", options: "Item" },
		{ fieldname: "fg_item", label: __("FG Item"), fieldtype: "Link", options: "Item" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{
			fieldname: "painting_stage",
			label: __("Stage"),
			fieldtype: "Select",
			options: ["", "Primer", "Base", "Topcoat"].join("\n"),
		},
		{
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: ["", "FG Item", "Customer"].join("\n"),
		},
	],
};
