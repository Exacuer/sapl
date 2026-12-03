// Copyright (c) 2026, parag and contributors

frappe.query_reports["Asset Disposal Report"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -12) },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "disposal_type", label: __("Disposal Type"), fieldtype: "Select", options: "\nScrap\nSell\nDonate" },
		{ fieldname: "workflow_state", label: __("Status"), fieldtype: "Select", options: "\nRequested\nApproved\nDisposed\nRejected" },
		{ fieldname: "reason", label: __("Reason"), fieldtype: "Select", options: "\nDamaged Beyond Repair\nObsolete\nEnd of Life\nLost or Stolen\nOther" },
		{ fieldname: "asset_category", label: __("Asset Category"), fieldtype: "Link", options: "Asset Category" },
	],
};
