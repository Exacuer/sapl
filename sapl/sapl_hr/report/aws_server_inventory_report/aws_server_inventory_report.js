// Copyright (c) 2026, parag and contributors

frappe.query_reports["AWS Server Inventory Report"] = {
	filters: [{ fieldname: "os_version", label: __("OS Version"), fieldtype: "Data" }],
};
