// Copyright (c) 2026, parag and contributors

frappe.query_reports["IT Renewal Report"] = {
	filters: [
		{ fieldname: "type", label: __("Type"), fieldtype: "Select", options: "\nSSL\nDomain" },
		{ fieldname: "expiring_within_days", label: __("Expiring Within (Days)"), fieldtype: "Int" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status" && data) {
			const color = { Expired: "red", "Expiring Soon": "orange", Active: "green" }[data.status] || "gray";
			value = `<span class="indicator-pill ${color}">${value}</span>`;
		}
		return value;
	},
};
