import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	# SSL.valid_daye was a typo; data moves to valid_date
	if frappe.db.has_column("SSL", "valid_daye"):
		rename_field("SSL", "valid_daye", "valid_date")
