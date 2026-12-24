"""Job Application documents: attachment fields on Job Applicant and the web form."""

from __future__ import annotations

import frappe

from sapl.utils.compat import save_standard_web_form
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sapl.hr.job_application_disclaimer import WEB_FORMS

# (fieldname, label, required on the web form). Shown right after Resume
# Attachment, in this order. Only required on the web form, not on the
# doctype, so existing applicants and HR-created ones can still be saved.
DOCUMENT_FIELDS = [
	("custom_aadhaar_card", "Aadhaar Card", 1),
	("custom_pan_card", "PAN Card", 0),
	("custom_10th_marksheet", "10th Marksheet", 0),
	("custom_12th_marksheet", "12th Marksheet", 0),
	("custom_degree_certificate", "Degree Certificate", 0),
	("custom_post_graduation_certificate", "Post Graduation Certificate", 0),
	("custom_experience_letter", "Experience / Relieving Letter", 0),
	("custom_salary_slip", "Latest Salary Slip", 0),
	("custom_passport_photo", "Passport Size Photo", 0),
]

ANCHOR_FIELD = "resume_attachment"


def ensure_custom_fields():
	fields = []
	insert_after = ANCHOR_FIELD
	for fieldname, label, _reqd in DOCUMENT_FIELDS:
		fields.append(
			{
				"fieldname": fieldname,
				"label": label,
				"fieldtype": "Attach",
				"insert_after": insert_after,
			}
		)
		insert_after = fieldname
	create_custom_fields({"Job Applicant": fields}, update=True)


# Web form layout: Resume + documents in a grid of this many columns
GRID_COLUMNS = 3
COLUMN_BREAKS = [f"custom_documents_column_{i}" for i in range(1, GRID_COLUMNS)]
# Ends the grid so the fields after it (Job Title, ...) are full width again
GRID_END_SECTION = "custom_documents_end_section"


def _grid_columns(fieldnames: list[str]) -> list[list[str]]:
	"""Deal fields across the columns so the grid reads left to right:
	row 1 = Resume, Aadhaar, PAN; row 2 = 10th, 12th, Degree; ..."""
	return [fieldnames[i::GRID_COLUMNS] for i in range(GRID_COLUMNS)]


def ensure_web_forms():
	"""Lay out Resume Attachment + the document fields as a 3-column grid on
	the web forms (Column / Section Breaks exist only on the web form)."""
	for name in WEB_FORMS:
		if not frappe.db.exists("Web Form", name):
			continue
		doc = frappe.get_doc("Web Form", name)
		existing = {row.fieldname: row for row in doc.web_form_fields}
		if ANCHOR_FIELD not in existing:
			continue

		def row_for(fieldname, values):
			row = existing.get(fieldname)
			if row:
				row.update(values)
				return row
			return doc.append("web_form_fields", {"fieldname": fieldname, **values})

		for fieldname, label, reqd in DOCUMENT_FIELDS:
			row_for(fieldname, {"fieldtype": "Attach", "label": label, "reqd": reqd})
		breaks = [row_for(cb, {"fieldtype": "Column Break", "label": "", "reqd": 0}) for cb in COLUMN_BREAKS]
		grid_end = row_for(GRID_END_SECTION, {"fieldtype": "Section Break", "label": "", "reqd": 0})

		rows = {row.fieldname: row for row in doc.web_form_fields}
		grid = []
		for i, column in enumerate(_grid_columns([ANCHOR_FIELD] + [f[0] for f in DOCUMENT_FIELDS])):
			if i:
				grid.append(breaks[i - 1])
			grid.extend(rows[f] for f in column)
		grid.append(grid_end)

		# Rebuild the order: everything else as is, the grid where the resume was
		grid_names = {r.fieldname for r in grid}
		ordered = []
		for row in doc.web_form_fields:
			if row.fieldname == ANCHOR_FIELD:
				ordered.extend(grid)
			elif row.fieldname not in grid_names:
				ordered.append(row)
		for idx, row in enumerate(ordered, start=1):
			row.idx = idx
		doc.web_form_fields = ordered
		save_standard_web_form(doc)


def ensure_job_application_documents():
	ensure_custom_fields()
	ensure_web_forms()
