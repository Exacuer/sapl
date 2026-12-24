"""Job Application disclaimer: custom fields, web form, and helpers."""

from __future__ import annotations

import frappe

from sapl.utils.compat import save_standard_web_form
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

DISCLAIMER_TEXT = (
	"By submitting this application, you consent to the collection, use, and processing "
	"of your personal information for recruitment and employment-related purposes. "
	"Your information will be handled confidentially by authorized personnel in accordance "
	"with applicable laws and company privacy policies. You confirm that the information "
	"provided is accurate and complete."
)

DISCLAIMER_HTML = f"""
<div class="sapl-job-disclaimer" style="margin: 0.5rem 0 1rem; padding: 0.75rem 1rem; border: 1px solid #e2e8f0; border-radius: 8px; background: #f8fafc; color: #334155; font-size: 0.95rem; line-height: 1.5;">
	<strong style="display:block; margin-bottom: 0.35rem;">Disclaimer</strong>
	<p style="margin: 0;">{DISCLAIMER_TEXT}</p>
</div>
"""

WEB_FORMS = ("job-applications", "job-application")


def ensure_custom_fields():
	create_custom_fields(
		{
			"Job Applicant": [
				{
					"fieldname": "custom_disclaimer_section",
					"label": "Disclaimer",
					"fieldtype": "Section Break",
					"insert_after": "notes",
					"collapsible": 0,
				},
				{
					"fieldname": "custom_disclaimer_html",
					"fieldtype": "HTML",
					"options": DISCLAIMER_HTML,
					"insert_after": "custom_disclaimer_section",
				},
				{
					"fieldname": "custom_accept_disclaimer",
					"label": "I have read and accept the disclaimer",
					"fieldtype": "Check",
					"insert_after": "custom_disclaimer_html",
					"reqd": 0,  # enforced in validate for new applications
					"default": "0",
				},
				{
					"fieldname": "custom_disclaimer_accepted_on",
					"label": "Disclaimer Accepted On",
					"fieldtype": "Datetime",
					"insert_after": "custom_accept_disclaimer",
					"read_only": 1,
				},
			]
		},
		update=True,
	)


def _web_form_has_field(doc, fieldname: str) -> bool:
	return any(f.fieldname == fieldname for f in doc.web_form_fields)


def ensure_web_forms():
	"""Append disclaimer HTML + acceptance checkbox to published Job Applicant web forms."""
	for name in WEB_FORMS:
		if not frappe.db.exists("Web Form", name):
			continue
		doc = frappe.get_doc("Web Form", name)
		changed = False

		if not _web_form_has_field(doc, "custom_disclaimer_section"):
			doc.append(
				"web_form_fields",
				{
					"fieldname": "custom_disclaimer_section",
					"fieldtype": "Section Break",
					"label": "Disclaimer",
					"reqd": 0,
				},
			)
			changed = True

		if not _web_form_has_field(doc, "custom_disclaimer_html"):
			doc.append(
				"web_form_fields",
				{
					"fieldname": "custom_disclaimer_html",
					"fieldtype": "HTML",
					"label": "Disclaimer",
					"options": DISCLAIMER_HTML,
					"reqd": 0,
				},
			)
			changed = True
		else:
			for row in doc.web_form_fields:
				if row.fieldname == "custom_disclaimer_html" and row.options != DISCLAIMER_HTML:
					row.options = DISCLAIMER_HTML
					changed = True

		if not _web_form_has_field(doc, "custom_accept_disclaimer"):
			doc.append(
				"web_form_fields",
				{
					"fieldname": "custom_accept_disclaimer",
					"fieldtype": "Check",
					"label": "I have read and accept the disclaimer",
					"reqd": 1,
					"default": "0",
				},
			)
			changed = True
		else:
			for row in doc.web_form_fields:
				if row.fieldname == "custom_accept_disclaimer" and not row.reqd:
					row.reqd = 1
					changed = True

		if changed:
			save_standard_web_form(doc)


def ensure_job_application_disclaimer():
	ensure_custom_fields()
	ensure_web_forms()
