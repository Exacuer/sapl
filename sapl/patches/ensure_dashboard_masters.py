import frappe
from sapl.setup.defaults import after_migrate


def execute():
	after_migrate()
	frappe.db.commit()
