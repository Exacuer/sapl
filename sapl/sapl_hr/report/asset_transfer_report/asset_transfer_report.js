// Copyright (c) 2026, parag and contributors
// For license information, please see license.txt

frappe.query_reports["Asset Transfer Report"] = {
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
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "asset",
			label: __("Asset"),
			fieldtype: "Link",
			options: "Asset",
		},
		{
			fieldname: "from_employee",
			label: __("From Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "to_employee",
			label: __("To Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
		{
			fieldname: "purpose",
			label: __("Purpose"),
			fieldtype: "Select",
			options: "\nTransfer\nTransfer and Issue\nIssue\nReceipt\nReturn to Company",
		}
	]
};
