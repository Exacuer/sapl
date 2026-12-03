import frappe

from sapl.employee_onboarding_documents import ensure_employee_onboarding_documents


def execute():
	ensure_employee_onboarding_documents()
	frappe.clear_cache()
	frappe.db.commit()
