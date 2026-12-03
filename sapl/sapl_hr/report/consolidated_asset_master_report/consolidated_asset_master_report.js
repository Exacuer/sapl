// Copyright (c) 2026, parag and contributors
// For license information, please see license.txt

frappe.query_reports["Consolidated Asset Master Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "asset_type",
			label: __("Asset Type"),
			fieldtype: "Select",
			options: "\nOwned\nClient\nRental\nAWS Server\nAll other registered assets",
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "asset_status",
			label: __("Asset Status"),
			fieldtype: "Select",
			options: "\nActive\nRepair\nSpare\nScrapped",
		},
		{
			fieldname: "asset_category",
			label: __("Asset Category"),
			fieldtype: "Link",
			options: "Asset Category",
		},
		{
			fieldname: "asset",
			label: __("Asset"),
			fieldtype: "Link",
			options: "Asset",
		},
		{
			fieldname: "employee",
			label: __("Assigned Employee"),
			fieldtype: "Link",
			options: "Employee",
		}
	],
	formatter: function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "asset_status" && data) {
			if (data.asset_status === "Active") {
				value = `<span class="indicator-pill green">${value}</span>`;
			} else if (data.asset_status === "Repair") {
				value = `<span class="indicator-pill orange">${value}</span>`;
			} else if (data.asset_status === "Spare") {
				value = `<span class="indicator-pill blue">${value}</span>`;
			} else if (data.asset_status === "Scrapped") {
				value = `<span class="indicator-pill red">${value}</span>`;
			}
		} else if (column.fieldname === "asset_type" && data) {
			if (data.asset_type === "Client") {
				value = `<span class="indicator-pill purple">${value}</span>`;
			} else if (data.asset_type === "Rental") {
				value = `<span class="indicator-pill yellow">${value}</span>`;
			} else if (data.asset_type === "AWS Server") {
				value = `<span class="indicator-pill cyan">${value}</span>`;
			} else if (data.asset_type === "Owned") {
				value = `<span class="indicator-pill green">${value}</span>`;
			}
		}
		return value;
	}
};