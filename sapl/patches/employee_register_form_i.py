"""Form I - Employee Register: Employee / Company fields and employment types."""

import frappe

from sapl.hr.employee_register import ensure_setup


def execute():
	frappe.reload_doc("sapl", "doctype", "employee_posting_detail")
	ensure_setup()
