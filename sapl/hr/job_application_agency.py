"""Job Application agency: Agency master and the web form Agency Name dropdown."""

from __future__ import annotations

import frappe

from sapl.utils.compat import save_standard_web_form

from sapl.hr.job_application_disclaimer import WEB_FORMS

AGENCY_FIELD = "custom_agency_name_"
OTHER_AGENCY_FIELD = "custom_preferance_person_agency_name_"
OTHER_AGENCY = "Other"

DEFAULT_AGENCIES = (
	"Naukri.com",
	"LinkedIn",
	"Indeed",
	"Accubiz Solutions",
	"Yajat Services",
	"TreSpheres Consulting Pvt Ltd",
	"ACRA",
	"HR Search India Pvt Ltd",
	"ABC India Kolhapur",
	"Company Website",
	"Employee Referral",
	"Direct Walk-in",
	OTHER_AGENCY,
)

SHOW_IF_OTHER = f"eval:doc.{AGENCY_FIELD}=='{OTHER_AGENCY}'"


def ensure_agencies():
	if not frappe.db.table_exists("Agency"):
		return

	for agency in DEFAULT_AGENCIES:
		if not frappe.db.exists("Agency", agency):
			frappe.get_doc({"doctype": "Agency", "agency_name": agency, "enabled": 1}).insert(
				ignore_permissions=True
			)


def ensure_web_forms():
	"""Agency Name dropdown in the Source section; free text only when "Other" is picked."""
	# Saving a web form fails when it lists a field the doctype does not have
	meta = frappe.get_meta("Job Applicant")
	if not (meta.has_field(AGENCY_FIELD) and meta.has_field(OTHER_AGENCY_FIELD)):
		return

	for name in WEB_FORMS:
		if not frappe.db.exists("Web Form", name):
			continue
		doc = frappe.get_doc("Web Form", name)
		fields = list(doc.web_form_fields)
		other_row = next((f for f in fields if f.fieldname == OTHER_AGENCY_FIELD), None)
		if not other_row:
			continue

		changed = False
		if not any(f.fieldname == AGENCY_FIELD for f in fields):
			agency_row = frappe.new_doc(
				"Web Form Field",
				parent_doc=doc,
				parentfield="web_form_fields",
			)
			agency_row.update({"fieldname": AGENCY_FIELD, "label": "Agency Name", "reqd": 1})
			fields.insert(fields.index(other_row), agency_row)
			changed = True

		# Select (not Link) so only enabled agencies are offered
		agency_row = next(f for f in fields if f.fieldname == AGENCY_FIELD)
		options = get_agency_options()
		if agency_row.fieldtype != "Select" or agency_row.options != options:
			agency_row.fieldtype = "Select"
			agency_row.options = options
			changed = True

		wanted = {
			"label": "Other Agency Name",
			"fieldtype": "Data",
			"reqd": 0,
			"depends_on": SHOW_IF_OTHER,
			"mandatory_depends_on": SHOW_IF_OTHER,
		}
		for key, value in wanted.items():
			if other_row.get(key) != value:
				other_row.set(key, value)
				changed = True

		if changed:
			for idx, row in enumerate(fields, start=1):
				row.idx = idx
			doc.web_form_fields = fields
			save_standard_web_form(doc)


def validate_other_agency(doc):
	if doc.get(AGENCY_FIELD) == OTHER_AGENCY and not (doc.get(OTHER_AGENCY_FIELD) or "").strip():
		frappe.throw(frappe._("Please enter the agency name for Other."), title=frappe._("Agency Required"))


def get_agency_options() -> str:
	"""Enabled agencies, with "Other" listed last."""
	agencies = frappe.get_all("Agency", filters={"enabled": 1}, pluck="name", order_by="agency_name asc")
	agencies.sort(key=lambda a: a == OTHER_AGENCY)
	return "\n" + "\n".join(agencies)


def ensure_job_application_agency():
	ensure_agencies()
	ensure_web_forms()
