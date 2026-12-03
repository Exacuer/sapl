# Copyright (c) 2026, parag and contributors
"""SSL certificates and domains with their expiry dates and days left."""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, today

SOURCES = (
	# type, doctype, expiry field
	("SSL", "SSL", "valid_date"),
	("Domain", "Domain management", "valid_up_to"),
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"label": _("Type"), "fieldname": "type", "fieldtype": "Data", "width": 90},
		{"label": _("Document Type"), "fieldname": "doctype", "fieldtype": "Data", "hidden": 1},
		{"label": _("Name"), "fieldname": "name", "fieldtype": "Dynamic Link", "options": "doctype", "width": 280},
		{"label": _("Valid Up To"), "fieldname": "valid_up_to", "fieldtype": "Date", "width": 120},
		{"label": _("Days Left"), "fieldname": "days_left", "fieldtype": "Int", "width": 100},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 140},
	]


def get_data(filters):
	within = frappe.utils.cint(filters.get("expiring_within_days"))
	rows = []
	for type_, doctype, field in SOURCES:
		if filters.get("type") and filters.type != type_:
			continue
		if not frappe.has_permission(doctype, "read"):
			continue
		for d in frappe.get_list(doctype, fields=["name", f"{field} as valid_up_to"]):
			days_left = date_diff(d.valid_up_to, today()) if d.valid_up_to else None
			if within and (days_left is None or days_left > within):
				continue
			rows.append(
				{
					"type": _(type_),
					"doctype": doctype,
					"name": d.name,
					"valid_up_to": d.valid_up_to,
					"days_left": days_left,
					"status": status(days_left),
				}
			)
	# Soonest expiry first, then the ones without a date
	return sorted(rows, key=lambda r: (r["valid_up_to"] is None, getdate(r["valid_up_to"]) if r["valid_up_to"] else None))


def status(days_left):
	if days_left is None:
		return _("No Expiry Date")
	if days_left < 0:
		return _("Expired")
	if days_left <= 30:
		return _("Expiring Soon")
	return _("Active")
