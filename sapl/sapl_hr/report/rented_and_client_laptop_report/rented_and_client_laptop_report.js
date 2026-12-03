// Copyright (c) 2026, parag and contributors

frappe.query_reports["Rented and Client Laptop Report"] = {
	filters: [
		{ fieldname: "laptop_type", label: __("Type"), fieldtype: "Select", options: "\nRented\nClient" },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "custodian", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "department", label: __("Department"), fieldtype: "Link", options: "Department" },
		{ fieldname: "location", label: __("Location"), fieldtype: "Link", options: "Location" },
		{ fieldname: "include_disposed", label: __("Include Sold / Scrapped"), fieldtype: "Check" },
	],
};
