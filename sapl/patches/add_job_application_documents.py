import frappe

from sapl.hr.job_application_documents import ensure_job_application_documents


def execute():
	ensure_job_application_documents()
	frappe.clear_cache()
	frappe.db.commit()
