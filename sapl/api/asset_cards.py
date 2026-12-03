"""Custom Number Cards for the Asset Management dashboard (date windows relative to today)."""

import frappe
from frappe.utils import add_days, add_years, today

ACTIVE = ["not in", ["Sold", "Scrapped", "Capitalized", "Decapitalized"]]


def _card(filters, label_route="Asset"):
	frappe.has_permission("Asset", "read", throw=True)
	return {
		"value": frappe.db.count("Asset", filters),
		"fieldtype": "Int",
		"route": ["List", label_route],
		"route_options": {k: v for k, v in filters.items() if k != "docstatus"},
	}


@frappe.whitelist()
def warranty_expiring(filters=None):
	"""Active assets whose warranty ends in the next 60 days."""
	return _card(
		{
			"docstatus": 1,
			"status": ACTIVE,
			"custom_warranty_end_date_": ["between", [today(), add_days(today(), 60)]],
		}
	)


@frappe.whitelist()
def replacement_due(filters=None):
	"""Active assets purchased 5 or more years ago."""
	return _card({"docstatus": 1, "status": ACTIVE, "purchase_date": ["<=", add_years(today(), -5)]})
