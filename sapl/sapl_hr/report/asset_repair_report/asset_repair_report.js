// Copyright (c) 2026, parag and contributors
// For license information, please see license.txt

frappe.query_reports["Asset Repair Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -12),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "repair_status",
			label: __("Repair Status"),
			fieldtype: "Select",
			options: "\nPending\nIn Progress\nCompleted\nIrreparable\nCancelled",
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "asset",
			label: __("Asset"),
			fieldtype: "Link",
			options: "Asset",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		}
	],
	formatter: function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "repair_status" && data) {
			if (data.repair_status === "Completed") {
				value = `<span class="indicator-pill green">${value}</span>`;
			} else if (data.repair_status === "In Progress") {
				value = `<span class="indicator-pill orange">${value}</span>`;
			} else if (data.repair_status === "Pending") {
				value = `<span class="indicator-pill yellow">${value}</span>`;
			} else if (data.repair_status === "Irreparable" || data.repair_status === "Cancelled") {
				value = `<span class="indicator-pill red">${value}</span>`;
			}
		}
		return value;
	}
};