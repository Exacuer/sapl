// Copyright (c) 2026, parag and contributors
// For license information, please see license.txt

frappe.query_reports["Asset Ledger Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "asset",
			label: __("Asset"),
			fieldtype: "Link",
			options: "Asset",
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
			fieldname: "event_type",
			label: __("Event Type"),
			fieldtype: "Select",
			options: "\nPurchased\nAssigned\nTransferred\nRepaired\nReturned\nScrapped",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		}
	],
	formatter: function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "event_type" && data) {
			if (data.event_type === "Purchased") {
				value = `<span class="indicator-pill green">${value}</span>`;
			} else if (data.event_type === "Assigned") {
				value = `<span class="indicator-pill blue">${value}</span>`;
			} else if (data.event_type === "Transferred") {
				value = `<span class="indicator-pill cyan">${value}</span>`;
			} else if (data.event_type === "Repaired") {
				value = `<span class="indicator-pill orange">${value}</span>`;
			} else if (data.event_type === "Returned") {
				value = `<span class="indicator-pill purple">${value}</span>`;
			} else if (data.event_type === "Scrapped") {
				value = `<span class="indicator-pill red">${value}</span>`;
			}
		}
		return value;
	}
};