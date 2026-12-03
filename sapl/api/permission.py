import frappe


def has_app_permission():
	"""Show Sapl HR on the apps screen for logged-in users."""
	return frappe.session.user != "Guest"
