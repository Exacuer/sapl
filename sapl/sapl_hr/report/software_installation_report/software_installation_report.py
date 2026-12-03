# Copyright (c) 2026, parag and contributors
"""Software catalogue with the assets each one is installed on (Asset > Installed Software)."""

import frappe
from frappe import _

ACTIVE = ("Sold", "Scrapped", "Capitalized", "Decapitalized")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.get("view") == "Asset Wise":
		return asset_wise(filters)
	return software_wise(filters)


def software_filters(filters):
	conditions = {}
	if filters.get("software"):
		conditions["name"] = filters.software
	if filters.get("license_type"):
		conditions["license_type"] = filters.license_type
	return conditions


def installations(filters):
	"""Installed Software rows on active assets the user can read."""
	asset_filters = {"docstatus": ["<", 2], "status": ["not in", ACTIVE]}
	if filters.get("company"):
		asset_filters["company"] = filters.company
	assets = {
		a.name: a
		for a in frappe.get_list(
			"Asset", filters=asset_filters, fields=["name", "asset_name", "custodian", "custom_employee_name", "location"]
		)
	}
	if not assets:
		return []
	rows = frappe.get_all(
		"Installed Software",
		filters={"parenttype": "Asset", "parentfield": "custom_installed_software", "parent": ["in", list(assets)]},
		fields=["parent", "software"],
	)
	return [(r.software, assets[r.parent]) for r in rows]


def software_wise(filters):
	columns = [
		{"label": _("Software"), "fieldname": "name", "fieldtype": "Link", "options": "Asset Software", "width": 220},
		{"label": _("License Type"), "fieldname": "license_type", "fieldtype": "Data", "width": 140},
		{"label": _("Preloaded"), "fieldname": "preloaded", "fieldtype": "Data", "width": 110},
		{"label": _("Installed On"), "fieldname": "installed_count", "fieldtype": "Int", "width": 110},
		{"label": _("Assets"), "fieldname": "assets", "fieldtype": "Small Text", "width": 400},
	]
	software = frappe.get_list(
		"Asset Software", filters=software_filters(filters), fields=["name", "license_type", "preloaded"], order_by="name"
	)
	by_software = {}
	for name, asset in installations(filters):
		by_software.setdefault(name, []).append(asset.name)
	for s in software:
		assets = sorted(by_software.get(s.name, []))
		s.installed_count = len(assets)
		s.assets = ", ".join(assets)
	software.sort(key=lambda s: (-s.installed_count, s.name))
	return columns, software


def asset_wise(filters):
	columns = [
		{"label": _("Asset"), "fieldname": "asset", "fieldtype": "Link", "options": "Asset", "width": 170},
		{"label": _("Asset Name"), "fieldname": "asset_name", "fieldtype": "Data", "width": 180},
		{"label": _("Custodian"), "fieldname": "custodian", "fieldtype": "Link", "options": "Employee", "width": 120},
		{"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 180},
		{"label": _("Location"), "fieldname": "location", "fieldtype": "Link", "options": "Location", "width": 140},
		{"label": _("Software"), "fieldname": "software", "fieldtype": "Link", "options": "Asset Software", "width": 200},
		{"label": _("License Type"), "fieldname": "license_type", "fieldtype": "Data", "width": 140},
	]
	software = {
		s.name: s.license_type
		for s in frappe.get_list("Asset Software", filters=software_filters(filters), fields=["name", "license_type"])
	}
	data = [
		{
			"asset": asset.name,
			"asset_name": asset.asset_name,
			"custodian": asset.custodian,
			"employee_name": asset.custom_employee_name,
			"location": asset.location,
			"software": name,
			"license_type": software[name],
		}
		for name, asset in installations(filters)
		if name in software
	]
	data.sort(key=lambda r: (r["asset"], r["software"]))
	return columns, data
