import frappe
from frappe import _
from frappe.utils import cint, now_datetime


def validate(doc, method=None):
	"""Require disclaimer acceptance for new Job Applicants; stamp acceptance time."""
	from sapl.hr.job_application_agency import validate_other_agency

	validate_other_agency(doc)

	if not doc.meta.has_field("custom_accept_disclaimer"):
		return

	accepted = cint(doc.get("custom_accept_disclaimer"))

	# New applications (web form / desk) must accept the disclaimer.
	if doc.is_new() and not accepted:
		frappe.throw(
			_("Please accept the disclaimer before submitting your application."),
			title=_("Disclaimer Required"),
		)

	if accepted and not doc.get("custom_disclaimer_accepted_on"):
		doc.custom_disclaimer_accepted_on = now_datetime()
	elif not accepted:
		doc.custom_disclaimer_accepted_on = None
