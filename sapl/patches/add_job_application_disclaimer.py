import frappe

from sapl.hr.job_application_disclaimer import ensure_job_application_disclaimer


def execute():
	ensure_job_application_disclaimer()
	frappe.clear_cache()
	frappe.db.commit()
