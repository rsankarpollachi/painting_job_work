// Copyright (c) 2026, Factryfact and contributors
// For license information, please see license.txt

frappe.query_reports["Customer Owned Stock"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: () => ({ filters: { disabled: 0 } }),
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "show_zero_qty",
			label: __("Show Zero Qty"),
			fieldtype: "Check",
			default: 0,
		},
	],

	tree: true,
	name_field: "id",
	parent_field: "parent_id",
	initial_depth: 1,

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);

		if (!data) return value;

		// Drill-down: Actual Qty on an item row → Stock Ledger
		if (column.fieldname === "actual_qty" && data.item_code && data.warehouse) {
			const route = `/app/query-report/Stock Ledger?item_code=${encodeURIComponent(
				data.item_code
			)}&warehouse=${encodeURIComponent(data.warehouse)}`;
			value = `<a href="${route}" target="_blank">${value}</a>`;
		}

		// Drill-down: Reserved Qty on an item row → Stock Reservation Entry list
		if (column.fieldname === "reserved_qty" && data.item_code && data.warehouse && flt(data.reserved_qty) > 0) {
			const route = `/app/stock-reservation-entry/view/list?item_code=${encodeURIComponent(
				data.item_code
			)}&warehouse=${encodeURIComponent(data.warehouse)}&status=Reserved`;
			value = `<a href="${route}" target="_blank">${value}</a>`;
		}

		// Bold the group rows
		if (data._is_group) {
			value = `<b>${value}</b>`;
		}

		return value;
	},
};
