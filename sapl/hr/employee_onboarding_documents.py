"""Employee Onboarding documents: the Job Applicant attachment fields on
Employee Onboarding and its pre-onboarding web form."""

from __future__ import annotations

import frappe

from sapl.utils.compat import save_standard_web_form
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sapl.hr.job_application_documents import DOCUMENT_FIELDS, GRID_COLUMNS, _grid_columns

DOCTYPE = "Employee Onboarding"
WEB_FORM = "employee-onboarding-final"

SECTION = "custom_candidate_documents_section"
SECTION_LABEL = "Candidate Documents"
# Placed after the existing Documents section (Declaration Form 11, ... Employee NDA)
INSERT_AFTER = "custom_employee_nda"
COLUMN_BREAKS = [f"custom_candidate_documents_column_{i}" for i in range(1, GRID_COLUMNS)]
# Ends the grid so the fields after it are full width again
GRID_END_SECTION = "custom_candidate_documents_end_section"

# (Employee Onboarding fieldname, Job Applicant fieldname, label, required on the web form)
FIELDS = [("custom_resume_attachment", "resume_attachment", "Resume Attachment", 1)] + [
	(fieldname, fieldname, label, reqd) for fieldname, label, reqd in DOCUMENT_FIELDS
]


def ensure_custom_fields():
	"""Section + the attach fields as a 3-column grid on the doctype as well."""
	fields = [{"fieldname": SECTION, "label": SECTION_LABEL, "fieldtype": "Section Break"}]
	for i, column in enumerate(_grid_columns([f[0] for f in FIELDS])):
		if i:
			fields.append({"fieldname": COLUMN_BREAKS[i - 1], "fieldtype": "Column Break"})
		fields.extend({"fieldname": f, "label": _label(f), "fieldtype": "Attach"} for f in column)

	insert_after = INSERT_AFTER
	for field in fields:
		field["insert_after"] = insert_after
		insert_after = field["fieldname"]
	create_custom_fields({DOCTYPE: fields}, update=True)


def _label(fieldname):
	return next(label for f, _ja, label, _reqd in FIELDS if f == fieldname)


def ensure_web_form():
	"""Add a "Candidate Documents" section to the pre-onboarding web form with the
	attach fields as a 3-column grid, before Educational Qualification."""
	if not frappe.db.exists("Web Form", WEB_FORM):
		return
	doc = frappe.get_doc("Web Form", WEB_FORM)
	existing = {row.fieldname: row for row in doc.web_form_fields if row.fieldname}

	def row_for(fieldname, values):
		row = existing.get(fieldname)
		if row:
			row.update(values)
			return row
		return doc.append("web_form_fields", {"fieldname": fieldname, **values})

	grid = [row_for(SECTION, {"fieldtype": "Section Break", "label": SECTION_LABEL, "reqd": 0})]
	for i, column in enumerate(_grid_columns([f[0] for f in FIELDS])):
		if i:
			grid.append(row_for(COLUMN_BREAKS[i - 1], {"fieldtype": "Column Break", "label": "", "reqd": 0}))
		for fieldname in column:
			reqd = next(r for f, _ja, _l, r in FIELDS if f == fieldname)
			grid.append(row_for(fieldname, {"fieldtype": "Attach", "label": _label(fieldname), "reqd": reqd}))
	grid.append(row_for(GRID_END_SECTION, {"fieldtype": "Section Break", "label": "", "reqd": 0}))

	# Rebuild the order: everything else as is, the grid before Educational
	# Qualification (or at the end if that section is not on the form)
	grid_ids = {id(r) for r in grid}
	others = [r for r in doc.web_form_fields if id(r) not in grid_ids]
	anchor = next(
		(i for i, r in enumerate(others) if r.fieldname == "custom_educational_qualification"), len(others)
	)
	ordered = others[:anchor] + grid + others[anchor:]
	for idx, row in enumerate(ordered, start=1):
		row.idx = idx
	doc.web_form_fields = ordered
	save_standard_web_form(doc)


def copy_from_job_applicant(doc, method=None):
	"""Fill empty document fields of a new Employee Onboarding from the linked
	Job Applicant, so files the candidate uploaded with the application carry
	over. Existing records are left as they are."""
	if not doc.is_new() or not doc.job_applicant or not doc.meta.has_field(FIELDS[0][0]):
		return
	missing = [(f, ja) for f, ja, _l, _r in FIELDS if not doc.get(f)]
	if not missing:
		return
	values = frappe.db.get_value("Job Applicant", doc.job_applicant, [ja for _f, ja in missing], as_dict=True)
	for fieldname, ja_fieldname in missing:
		if values and values.get(ja_fieldname):
			doc.set(fieldname, values[ja_fieldname])


def copy_attachments_to_employee(doc, method=None):
	"""Attach the Employee Onboarding's files to the Employee created from it.
	The files are shared (same file_url), not duplicated on disk."""
	onboarding = doc.get("custom_employee_onboarding")
	if not onboarding:
		return
	already = set(
		frappe.get_all(
			"File",
			filters={"attached_to_doctype": "Employee", "attached_to_name": doc.name},
			pluck="file_url",
		)
	)
	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": DOCTYPE, "attached_to_name": onboarding, "is_folder": 0},
		fields=["file_url", "file_name", "is_private"],
		order_by="creation asc",
	)
	for f in files:
		if not f.file_url or f.file_url in already:
			continue
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": f.file_url,
				"file_name": f.file_name,
				"is_private": f.is_private,
				"attached_to_doctype": "Employee",
				"attached_to_name": doc.name,
			}
		).insert(ignore_permissions=True)
		already.add(f.file_url)


def ensure_employee_onboarding_documents():
	ensure_custom_fields()
	ensure_web_form()
