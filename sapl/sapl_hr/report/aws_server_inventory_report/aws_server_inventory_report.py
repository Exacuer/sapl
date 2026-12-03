# Copyright (c) 2026, parag and contributors
"""AWS servers with their OS and capacity, with totals."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"label": _("Server"), "fieldname": "name", "fieldtype": "Link", "options": "SAPL AWS Server Inventory", "width": 200},
		{"label": _("Friendly Name"), "fieldname": "friendly_name", "fieldtype": "Data", "width": 200},
		{"label": _("OS Version"), "fieldname": "os_version", "fieldtype": "Data", "width": 180},
		{"label": _("Cores"), "fieldname": "core", "fieldtype": "Int", "width": 90},
		{"label": _("RAM (GB)"), "fieldname": "ram", "fieldtype": "Int", "width": 100},
		{"label": _("Total Disk Space"), "fieldname": "total_disc_space", "fieldtype": "Data", "width": 150},
	]
	conditions = {}
	if filters.get("os_version"):
		conditions["os_version"] = ["like", f"%{filters.os_version}%"]
	data = frappe.get_list(
		"SAPL AWS Server Inventory",
		filters=conditions,
		fields=["name", "friendly_name", "os_version", "core", "ram", "total_disc_space"],
		order_by="name",
	)
	summary = [
		{"label": _("Servers"), "value": len(data), "indicator": "Blue", "datatype": "Int"},
		{"label": _("Total Cores"), "value": sum(d.core or 0 for d in data), "indicator": "Green", "datatype": "Int"},
		{"label": _("Total RAM (GB)"), "value": sum(d.ram or 0 for d in data), "indicator": "Green", "datatype": "Int"},
	]
	return columns, data, None, None, summary
