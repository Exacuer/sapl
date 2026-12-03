// Copyright (c) 2026, parag and contributors

frappe.query_reports["Software Installation Report"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", options: "Software Wise\nAsset Wise", default: "Software Wise" },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "software", label: __("Software"), fieldtype: "Link", options: "Asset Software" },
		{
			fieldname: "license_type", label: __("License Type"), fieldtype: "Select",
			options: "\nLicensed\nFree\nFree / Licensed\nTo be specified",
		},
	],
};
