frappe.query_reports["Job Aging By Stage"] = {
	filters: [
		{ fieldname: "work_order", label: __("Work Order"), fieldtype: "Link", options: "Work Order" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{
			fieldname: "painting_stage",
			label: __("Stage"),
			fieldtype: "Select",
			options: ["", "Primer", "Base", "Topcoat"].join("\n"),
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["", "Open", "Work In Progress", "On Hold", "Completed", "Material Transferred"].join("\n"),
		},
		{ fieldname: "from_date", label: __("Created From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Created To"), fieldtype: "Date" },
	],

	formatter(value, row, column, data, default_formatter) {
		const v = default_formatter(value, row, column, data);
		if (column.fieldname === "age_h" && data && data.age_h != null) {
			if (data.age_h >= 48) return `<span style="color:#c0392b;font-weight:600">${v}</span>`;
			if (data.age_h >= 24) return `<span style="color:#d68910;font-weight:600">${v}</span>`;
		}
		if (column.fieldname === "dry_remaining_h" && data && data.dry_remaining_h != null && data.dry_remaining_h > 0) {
			return `<span style="color:#2874a6">${v}</span>`;
		}
		return v;
	},
};
