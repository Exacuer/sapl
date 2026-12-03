import frappe

from sapl.job_application_documents import ensure_web_forms


def execute():
	ensure_web_forms()
	frappe.clear_cache()
	frappe.db.commit()
