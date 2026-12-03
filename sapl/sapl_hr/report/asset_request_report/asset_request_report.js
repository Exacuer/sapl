// Copyright (c) 2026, parag and contributors

frappe.query_reports["Asset Request Report"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -12) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "workflow_state", label: __("Status"), fieldtype: "Select", options: "\nRequested\nApproved\nOrdered\nReceived\nRejected" },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "requested_by", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "request_type", label: __("Request Type"), fieldtype: "Select", options: "\nNew Joinee\nReplacement\nAdditional\nUpgrade" },
		{ fieldname: "asset_category", label: __("Asset Category"), fieldtype: "Link", options: "Asset Category" },
		{ fieldname: "priority", label: __("Priority"), fieldtype: "Select", options: "\nLow\nMedium\nHigh\nCritical" },
	],
};
