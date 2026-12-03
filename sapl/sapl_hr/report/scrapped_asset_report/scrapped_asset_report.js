// Copyright (c) 2026, parag and contributors
// For license information, please see license.txt

frappe.query_reports["Scrapped Asset Report"] = {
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
			fieldname: "scrap_reason",
			label: __("Scrap Reason"),
			fieldtype: "Select",
			options: "\nEnd-of-Life\nIrreparable\nObsolete\nScrapped\nSold\nOther",
		},
		{
			fieldname: "disposal_method",
			label: __("Disposal Method"),
			fieldtype: "Select",
			options: "\nRecycled\nSold\nDestroyed\nOther",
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
			label: __("Last Assigned Employee"),
			fieldtype: "Link",
			options: "Employee",
		}
	],
	formatter: function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "scrap_reason" && data) {
			if (data.scrap_reason === "Irreparable") {
				value = `<span class="indicator-pill red">${value}</span>`;
			} else if (data.scrap_reason === "End-of-Life" || data.scrap_reason === "Obsolete") {
				value = `<span class="indicator-pill orange">${value}</span>`;
			} else {
				value = `<span class="indicator-pill gray">${value}</span>`;
			}
		}
		return value;
	}
};