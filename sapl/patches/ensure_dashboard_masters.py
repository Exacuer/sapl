import frappe
from sapl.setup import after_migrate


def execute():
	after_migrate()
	frappe.db.commit()
