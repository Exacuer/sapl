"""Form I - Employee Register (Maharashtra Wage Rules, 2026).

* Employee fields the register needs (personal, company, ID details, posting history)
  and the establishment details for its header on Company: ``ensure_setup`` (patch).
* The register itself: ``get_register_rows`` (Script Report "Employee Register") and
  ``download_form_i`` (the Excel file in the prescribed Form I layout).
"""

from __future__ import annotations

import io
import os
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from sapl.utils.form_layout import move_fields
from frappe.utils import cstr, flt, fmt_money, formatdate, now_datetime, strip_html

FORM_TITLE = "FORM I – Employee Register"
RULE_REFERENCE = "(See Rule 40(1)(ii))"

EMPLOYMENT_TYPES = ("Permanent", "Temporary", "Fixed Term", "Trainee (Badli)")
CATEGORY_CODES = {"Highly Skilled": "HS", "Skilled": "S", "Semi-Skilled": "SS", "Unskilled": "US"}

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

EMPLOYEE_FIELDS = [
	# Personal Details
	{
		"fieldname": "custom_nationality",
		"label": "Nationality",
		"fieldtype": "Data",
		"default": "Indian",
		"insert_after": "custom_place_of_birth",
	},
	{
		"fieldname": "custom_nominee_section",
		"label": "Nominee & Specimen Signature",
		"fieldtype": "Section Break",
		"insert_after": "health_details",
	},
	{
		"fieldname": "custom_nominee_name",
		"label": "Nominee Name",
		"fieldtype": "Data",
		"insert_after": "custom_nominee_section",
	},
	{
		"fieldname": "custom_nominee_relation",
		"label": "Relation with Nominee",
		"fieldtype": "Data",
		"insert_after": "custom_nominee_name",
	},
	{
		"fieldname": "custom_nominee_cb",
		"fieldtype": "Column Break",
		"insert_after": "custom_nominee_relation",
	},
	{
		"fieldname": "custom_specimen_signature",
		"label": "Specimen Signature / Thumb Impression",
		"fieldtype": "Attach Image",
		"insert_after": "custom_nominee_cb",
	},
	# Overview > Company Details
	{
		"fieldname": "custom_employee_category",
		"label": "Employee Category",
		"fieldtype": "Select",
		"options": "\n" + "\n".join(CATEGORY_CODES),
		"insert_after": "employment_type",
	},
	{
		"fieldname": "custom_service_book_number",
		"label": "Service Book Number",
		"fieldtype": "Data",
		"insert_after": "custom_manager_name",
	},
	{
		"fieldname": "custom_company_remarks_section",
		"fieldtype": "Section Break",
		"insert_after": "grade",
	},
	{
		"fieldname": "custom_company_remarks",
		"label": "Remarks",
		"fieldtype": "Small Text",
		"insert_after": "custom_company_remarks_section",
	},
	# Salary > ID Details (custom_nps__pran_no is moved in after UAN, see FIELD_MOVES)
	{
		"fieldname": "custom_esic_ip_number",
		"label": "ESIC IP Number",
		"fieldtype": "Data",
		"insert_after": "custom_nps__pran_no",
	},
	{
		"fieldname": "custom_lin",
		"label": "Labour Identification Number (LIN)",
		"fieldtype": "Data",
		"insert_after": "custom_esic_ip_number",
	},
	# Employment History > Details of Posting (after History in Company, see FIELD_MOVES)
	{
		"fieldname": "custom_posting_details_section",
		"label": "Details of Posting",
		"fieldtype": "Section Break",
		"insert_after": "internal_work_history",
	},
	{
		"fieldname": "custom_posting_details",
		"label": "Details of Posting",
		"fieldtype": "Table",
		"options": "Employee Posting Detail",
		"insert_after": "custom_posting_details_section",
	},
]

# Existing fields moved to where the register asks for them: (fieldname, after)
FIELD_MOVES = [
	("custom_mother_name", "custom_father_name"),
	("custom_nps__pran_no", "provident_fund_account"),
	("history_in_company", "custom_employment_history_html"),
	("internal_work_history", "history_in_company"),
	("custom_posting_details_section", "internal_work_history"),
	("custom_posting_details", "custom_posting_details_section"),
]

# Existing fields relabelled: fieldname -> label
FIELD_LABELS = {
	"custom_mother_name": "Mother's Name",
	"custom_nps__pran_no": "EPS/NPS Number",
}

COMPANY_FIELDS = [
	{
		"fieldname": "custom_employee_register_section",
		"label": "Employee Register (Form I)",
		"fieldtype": "Section Break",
		"insert_after": "registration_details",
		"collapsible": 1,
	},
	{
		"fieldname": "custom_establishment_name",
		"label": "Name of the Establishment",
		"fieldtype": "Data",
		"insert_after": "custom_employee_register_section",
	},
	{
		"fieldname": "custom_employer_name",
		"label": "Name of the Employer",
		"fieldtype": "Data",
		"insert_after": "custom_establishment_name",
	},
	{
		"fieldname": "custom_employee_register_cb",
		"fieldtype": "Column Break",
		"insert_after": "custom_employer_name",
	},
	{
		"fieldname": "custom_owner_name",
		"label": "Name of the Owner",
		"fieldtype": "Data",
		"insert_after": "custom_employee_register_cb",
	},
	{
		"fieldname": "custom_establishment_registration_no",
		"label": "Registration Number of the Establishment",
		"fieldtype": "Data",
		"insert_after": "custom_owner_name",
	},
]


def ensure_setup():
	ensure_employment_types()
	create_custom_fields({"Employee": EMPLOYEE_FIELDS, "Company": COMPANY_FIELDS}, update=True)
	for fieldname, label in FIELD_LABELS.items():
		set_label("Employee", fieldname, label)
	move_fields("Employee", FIELD_MOVES)
	frappe.clear_cache(doctype="Employee")
	frappe.clear_cache(doctype="Company")


def ensure_employment_types():
	"""Permanent / Temporary / Fixed Term / Trainee (Badli). "Full-time" becomes
	"Permanent", which also updates every employee (and other record) linked to it."""
	if frappe.db.exists("Employment Type", "Full-time") and not frappe.db.exists("Employment Type", "Permanent"):
		from frappe.model.rename_doc import rename_doc

		rename_doc("Employment Type", "Full-time", "Permanent", force=True, ignore_permissions=True, show_alert=False)
		frappe.db.set_value("Employment Type", "Permanent", "employee_type_name", "Permanent")
	elif frappe.db.exists("Employment Type", "Full-time"):
		frappe.db.sql(
			"update tabEmployee set employment_type = 'Permanent' where employment_type = 'Full-time'"
		)

	for name in EMPLOYMENT_TYPES:
		if not frappe.db.exists("Employment Type", name):
			frappe.get_doc({"doctype": "Employment Type", "employee_type_name": name}).insert(
				ignore_permissions=True
			)


def set_label(doctype, fieldname, label):
	custom_field = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": fieldname})
	if custom_field:
		frappe.db.set_value("Custom Field", custom_field, "label", label)
	elif frappe.get_meta(doctype).has_field(fieldname):
		make_property_setter(doctype, fieldname, "label", label, "Data", validate_fields_for_doctype=False)


# ---------------------------------------------------------------------------
# Register rows
# ---------------------------------------------------------------------------

# (key, label, width in report px, width in Excel characters)
FORM_I_COLUMNS = [
	("sr_no", "S.No", 50, 6),
	("employee_code", "Employee Code", 110, 14),
	("name_", "Name", 140, 18),
	("surname", "Surname", 120, 16),
	("gender", "Gender", 80, 10),
	("relatives", "Father's/Mother's/Spouse Name", 200, 28),
	("date_of_birth", "Date of Birth", 100, 12),
	("place_of_birth", "Place of Birth", 120, 16),
	("nationality", "Nationality", 100, 12),
	("education_level", "Education Level", 160, 22),
	("date_of_joining", "Date of Joining", 100, 12),
	("designation", "Designation", 140, 18),
	("category", "Category (HS/S/SS/US)", 90, 11),
	("employment_type", "Type of Employment (P/T/FT/T/B)", 140, 16),
	("posting", "Details of Posting", 240, 34),
	("pay", "Pay", 110, 14),
	("promotion", "Promotion", 240, 34),
	("mobile", "Mobile Number", 120, 14),
	("uan", "UAN", 120, 15),
	("pan", "PAN", 110, 13),
	("nominee", "Nominee", 150, 20),
	("family", "Details of Family", 200, 28),
	("eps_nps", "EPS/NPS", 120, 15),
	("esic_ip", "ESIC IP No.", 120, 15),
	("aadhaar", "Aadhaar No.", 130, 16),
	("bank_ac", "Bank A/c Number", 140, 18),
	("bank", "Bank", 130, 18),
	("ifsc", "Branch (IFSC)", 120, 14),
	("present_address", "Present Address", 220, 30),
	("permanent_address", "Permanent Address", 220, 30),
	("service_book_no", "Service Book No.", 120, 14),
	("date_of_exit", "Date of Exit", 100, 12),
	("reason_for_exit", "Reason for Exit", 180, 24),
	("identification_mark", "Mark of Identification", 180, 24),
	("photo", "Photo", 80, 12),
	("signature", "Specimen Signature / Thumb Impression", 120, 16),
	("remarks", "Remarks", 200, 26),
]
IMAGE_COLUMNS = ("photo", "signature")

EMPLOYEE_QUERY_FIELDS = (
	"name",
	"first_name",
	"middle_name",
	"last_name",
	"employee_name",
	"gender",
	"custom_father_name",
	"custom_mother_name",
	"custom_spouse_name",
	"date_of_birth",
	"custom_place_of_birth",
	"custom_state_of_birth",
	"custom_country_of_birth",
	"custom_nationality",
	"date_of_joining",
	"designation",
	"custom_employee_category",
	"employment_type",
	"ctc",
	"custom_cost_to_company_ctc",
	"salary_currency",
	"custom_primary_mobile_number",
	"custom_mobile_number",
	"cell_number",
	"provident_fund_account",
	"pan_number",
	"custom_nominee_name",
	"custom_nominee_relation",
	"family_background",
	"custom_nps__pran_no",
	"custom_esic_ip_number",
	"custom_aadhar_card_no",
	"bank_name",
	"bank_ac_no",
	"ifsc_code",
	"custom_other_bank_name",
	"custom_other_bank_ac_no",
	"custom_other_bank_ifsc_code",
	"current_address",
	"permanent_address",
	"custom_service_book_number",
	"relieving_date",
	"reason_for_leaving",
	"custom_identification_mark1",
	"custom_identification_mark_2",
	"image",
	"custom_specimen_signature",
	"custom_company_remarks",
	"status",
)


def get_report_columns():
	columns = []
	for key, label, width, _excel_width in FORM_I_COLUMNS:
		fieldtype = "Data"
		if key in IMAGE_COLUMNS:
			label = f"{label} (attached)"
		columns.append({"fieldname": key, "label": _(label), "fieldtype": fieldtype, "width": width})
	return columns


def get_employees(filters):
	filters = frappe._dict(filters or {})
	if not filters.company:
		frappe.throw(_("Please select a Company"))
	conditions = {"company": filters.company}
	for key in ("status", "department", "employment_type"):
		if filters.get(key):
			conditions[key] = filters.get(key)
	if filters.get("employee"):
		conditions["name"] = filters.employee

	meta = frappe.get_meta("Employee")
	fields = [f for f in EMPLOYEE_QUERY_FIELDS if f == "name" or meta.has_field(f)]
	# get_list applies the user's Employee permissions
	return frappe.get_list(
		"Employee",
		filters=conditions,
		fields=fields,
		order_by="date_of_joining asc, name asc",
		limit_page_length=0,
	)


def get_children(doctype, parentfield, parents, order_by="idx asc"):
	"""{employee: [rows]} for one child table of Employee."""
	out = {}
	if not parents or not frappe.db.exists("DocType", doctype):
		return out
	for row in frappe.get_all(
		doctype,
		filters={"parenttype": "Employee", "parentfield": parentfield, "parent": ["in", parents]},
		fields=["*"],
		order_by=f"parent asc, {order_by}",
	):
		out.setdefault(row.parent, []).append(row)
	return out


def get_register_rows(filters, employees=None):
	employees = employees if employees is not None else get_employees(filters)
	names = [e.name for e in employees]
	education = get_children("Employee Education", "education", names)
	history = get_children("Employee Internal Work History", "internal_work_history", names, "from_date asc, idx asc")
	postings = get_children("Employee Posting Detail", "custom_posting_details", names, "from_date asc, idx asc")

	rows = []
	for sr_no, e in enumerate(employees, start=1):
		rows.append(
			{
				"employee": e.name,
				"sr_no": sr_no,
				"employee_code": e.name,
				"name_": " ".join(filter(None, [e.first_name, e.middle_name])) or e.employee_name,
				"surname": e.last_name or "",
				"gender": e.gender or "",
				"relatives": _lines(
					[
						("Father", e.get("custom_father_name")),
						("Mother", e.get("custom_mother_name")),
						("Spouse", e.get("custom_spouse_name")),
					]
				),
				"date_of_birth": _date(e.date_of_birth),
				"place_of_birth": ", ".join(
					filter(None, [e.get("custom_place_of_birth"), e.get("custom_state_of_birth")])
				),
				"nationality": e.get("custom_nationality") or "",
				"education_level": "\n".join(
					" – ".join(filter(None, [r.qualification, r.level, cstr(r.year_of_passing or "")]))
					for r in education.get(e.name, [])
				),
				"date_of_joining": _date(e.date_of_joining),
				"designation": e.designation or "",
				"category": CATEGORY_CODES.get(e.get("custom_employee_category"), ""),
				"employment_type": e.employment_type or "",
				"posting": "\n".join(_posting_text(r) for r in postings.get(e.name, [])),
				"pay": _pay(e),
				"promotion": "\n".join(_history_text(r) for r in history.get(e.name, [])),
				"mobile": e.get("custom_primary_mobile_number") or e.get("custom_mobile_number") or e.get("cell_number") or "",
				"uan": e.get("provident_fund_account") or "",
				"pan": e.get("pan_number") or "",
				"nominee": (e.get("custom_nominee_name") or "")
				+ (f" ({e.custom_nominee_relation})" if e.get("custom_nominee_relation") else ""),
				"family": strip_html(e.get("family_background") or ""),
				"eps_nps": e.get("custom_nps__pran_no") or "",
				"esic_ip": e.get("custom_esic_ip_number") or "",
				"aadhaar": e.get("custom_aadhar_card_no") or "",
				**_bank(e),
				"present_address": e.get("current_address") or "",
				"permanent_address": e.get("permanent_address") or "",
				"service_book_no": e.get("custom_service_book_number") or "",
				"date_of_exit": _date(e.relieving_date),
				"reason_for_exit": e.get("reason_for_leaving") or "",
				"identification_mark": "\n".join(
					filter(None, [e.get("custom_identification_mark1"), e.get("custom_identification_mark_2")])
				),
				"photo": e.get("image") or "",
				"signature": e.get("custom_specimen_signature") or "",
				"remarks": e.get("custom_company_remarks") or "",
			}
		)
	return rows


def _date(value):
	return formatdate(value, "dd-mm-yyyy") if value else ""


def _lines(pairs):
	return "\n".join(f"{label}: {value}" for label, value in pairs if value)


def _period(r):
	if not r.from_date and not r.to_date:
		return ""
	if not r.to_date:
		return f"{_date(r.from_date)} till date"
	return f"{_date(r.from_date) or '…'} to {_date(r.to_date)}"


def _posting_text(r):
	place = ", ".join(filter(None, [r.location, r.branch]))
	if r.posting_type == "Client Site" and r.client_name:
		place = f"{r.client_name}" + (f", {place}" if place else "")
	role = " / ".join(filter(None, [r.designation, r.department]))
	parts = [f"{r.posting_type}: {place}" if place else r.posting_type, role, _period(r), r.remarks]
	return " | ".join(filter(None, parts))


def _history_text(r):
	role = " / ".join(filter(None, [r.designation, r.department, r.branch]))
	return " | ".join(filter(None, [role, _period(r)]))


def _pay(e):
	if flt(e.get("ctc")):
		return fmt_money(e.ctc, currency=e.get("salary_currency") or None)
	return cstr(e.get("custom_cost_to_company_ctc") or "")


def _bank(e):
	"""Primary (Axis) account, else the other account."""
	if e.get("bank_ac_no"):
		return {"bank_ac": e.bank_ac_no, "bank": e.get("bank_name") or "", "ifsc": e.get("ifsc_code") or ""}
	return {
		"bank_ac": e.get("custom_other_bank_ac_no") or "",
		"bank": e.get("custom_other_bank_name") or "",
		"ifsc": e.get("custom_other_bank_ifsc_code") or "",
	}


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------


@frappe.whitelist()
def download_form_i(filters=None):
	filters = frappe._dict(frappe.parse_json(filters) or {})
	if not frappe.get_doc("Report", "Employee Register").is_permitted():
		frappe.throw(_("Not permitted to download the Employee Register"), frappe.PermissionError)

	frappe.response["filename"] = "Form I - Employee Register - {0} - {1}.xlsx".format(
		filters.company or "", formatdate(now_datetime(), "dd-mm-yyyy")
	)
	frappe.response["filecontent"] = build_workbook(filters)
	frappe.response["type"] = "binary"


def build_workbook(filters):
	from openpyxl import Workbook

	employees = get_employees(filters)
	wb = Workbook()
	_form_i_sheet(wb.active, filters, get_register_rows(filters, employees))
	names = [e.name for e in employees]
	employee_names = {e.name: e.employee_name for e in employees}
	for title, doctype, parentfield, order_by in (
		("History in Company", "Employee Internal Work History", "internal_work_history", "from_date asc, idx asc"),
		("Details of Posting", "Employee Posting Detail", "custom_posting_details", "from_date asc, idx asc"),
		("Education", "Employee Education", "education", "idx asc"),
		("Previous Work Experience", "Employee External Work History", "external_work_history", "idx asc"),
	):
		_child_sheet(wb.create_sheet(title), doctype, get_children(doctype, parentfield, names, order_by), employee_names)
	_all_details_sheet(wb.create_sheet("All Employee Details"), names)

	out = io.BytesIO()
	wb.save(out)
	return out.getvalue()


def _styles():
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

	thin = Side(style="thin", color="000000")
	return frappe._dict(
		border=Border(left=thin, right=thin, top=thin, bottom=thin),
		header_fill=PatternFill("solid", fgColor="D9D9D9"),
		bold=Font(bold=True),
		title=Font(bold=True, size=14),
		wrap_top=Alignment(wrap_text=True, vertical="top"),
		wrap_center=Alignment(wrap_text=True, vertical="center", horizontal="center"),
	)


def _form_i_sheet(ws, filters, rows):
	from openpyxl.styles import Alignment, Font
	from openpyxl.utils import get_column_letter

	s = _styles()
	ncols = len(FORM_I_COLUMNS)
	company = frappe.db.get_value("Company", filters.company, "*", as_dict=True) or frappe._dict()

	ws.title = "Form I"
	ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
	ws.cell(1, 1, FORM_TITLE).font = s.title
	ws.cell(1, 1).alignment = Alignment(horizontal="center")
	ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
	ws.cell(2, 1, RULE_REFERENCE).font = Font(italic=True)
	ws.cell(2, 1).alignment = Alignment(horizontal="center")

	header = [
		("Name of the Establishment", company.get("custom_establishment_name") or company.get("company_name")),
		("Name of the Employer", company.get("custom_employer_name")),
		("Name of the Owner", company.get("custom_owner_name")),
		("Registration Number of the Establishment", company.get("custom_establishment_registration_no")),
	]
	for i, (label, value) in enumerate(header, start=4):
		ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
		ws.merge_cells(start_row=i, start_column=5, end_row=i, end_column=12)
		ws.cell(i, 1, f"{label}:").font = s.bold
		ws.cell(i, 5, value or "")

	head_row = 9
	for col, (_key, label, _w, width) in enumerate(FORM_I_COLUMNS, start=1):
		cell = ws.cell(head_row, col, label)
		cell.font, cell.fill, cell.border, cell.alignment = s.bold, s.header_fill, s.border, s.wrap_center
		ws.column_dimensions[get_column_letter(col)].width = width
	ws.row_dimensions[head_row].height = 45

	for r, row in enumerate(rows, start=head_row + 1):
		has_image = False
		for col, (key, *_rest) in enumerate(FORM_I_COLUMNS, start=1):
			cell = ws.cell(r, col)
			cell.border, cell.alignment = s.border, s.wrap_top
			if key in IMAGE_COLUMNS:
				has_image |= _add_image(ws, cell.coordinate, row.get(key))
			else:
				cell.value = row.get(key)
		if has_image:
			ws.row_dimensions[r].height = 50

	footer = head_row + len(rows) + 2
	ws.cell(footer, 1, _("Generated on {0}").format(formatdate(now_datetime(), "dd-mm-yyyy"))).font = Font(
		italic=True, size=9
	)

	ws.freeze_panes = ws.cell(head_row + 1, 4)
	ws.print_title_rows = f"{head_row}:{head_row}"
	ws.page_setup.orientation = "landscape"
	ws.page_setup.paperSize = ws.PAPERSIZE_A3
	ws.page_setup.fitToWidth = 1
	ws.page_setup.fitToHeight = 0
	ws.sheet_properties.pageSetUpPr.fitToPage = True


def _add_image(ws, anchor, file_url):
	"""Embed a small copy of an attached image; False when it is missing or unreadable."""
	path = _local_file_path(file_url)
	if not path:
		return False
	try:
		from openpyxl.drawing.image import Image as XLImage
		from PIL import Image

		with Image.open(path) as img:
			img = img.convert("RGB")
			img.thumbnail((60, 60))
			buf = io.BytesIO()
			img.save(buf, format="PNG")
		buf.seek(0)
		picture = XLImage(buf)
		ws.add_image(picture, anchor)
		return True
	except Exception:
		return False


def _local_file_path(file_url):
	if not file_url:
		return None
	url = unquote(file_url.split("?")[0])
	if url.startswith("/private/files/"):
		folder, name = frappe.get_site_path("private", "files"), url[len("/private/files/") :]
	elif url.startswith("/files/"):
		folder, name = frappe.get_site_path("public", "files"), url[len("/files/") :]
	else:
		return None
	folder = os.path.realpath(folder)
	path = os.path.realpath(os.path.join(folder, name))
	if not path.startswith(folder + os.sep) or not os.path.isfile(path):
		return None
	return path


SKIP_FIELDTYPES = {
	"Section Break",
	"Column Break",
	"Tab Break",
	"HTML",
	"Button",
	"Table",
	"Table MultiSelect",
	"Image",
	"Fold",
	"Heading",
	"Password",
}


def _value_fields(doctype, skip=()):
	return [
		df
		for df in frappe.get_meta(doctype).fields
		if df.fieldtype not in SKIP_FIELDTYPES and not df.hidden and df.fieldname not in skip
	]


def _cell_value(df, value):
	if value in (None, ""):
		return ""
	if df.fieldtype == "Date":
		return _date(value)
	if df.fieldtype in ("Text Editor", "HTML Editor"):
		return strip_html(cstr(value))
	if df.fieldtype in ("Int", "Float", "Currency", "Percent", "Check"):
		return value
	return cstr(value)


def _write_table(ws, headers, rows, widths=None):
	from openpyxl.utils import get_column_letter

	s = _styles()
	for col, label in enumerate(headers, start=1):
		cell = ws.cell(1, col, label)
		cell.font, cell.fill, cell.border, cell.alignment = s.bold, s.header_fill, s.border, s.wrap_center
		ws.column_dimensions[get_column_letter(col)].width = (widths or {}).get(col, 18)
	for r, values in enumerate(rows, start=2):
		for col, value in enumerate(values, start=1):
			cell = ws.cell(r, col, value)
			cell.border, cell.alignment = s.border, s.wrap_top
	ws.freeze_panes = "C2"


def _child_sheet(ws, doctype, children, employee_names):
	if not frappe.db.exists("DocType", doctype):
		return
	fields = _value_fields(doctype)
	rows = []
	for employee, entries in children.items():
		for entry in entries:
			rows.append(
				[employee, employee_names.get(employee, "")] + [_cell_value(df, entry.get(df.fieldname)) for df in fields]
			)
	_write_table(ws, ["Employee Code", "Employee Name"] + [df.label for df in fields], rows)


def _all_details_sheet(ws, names):
	"""Every field of the employee master, one row per employee."""
	fields = _value_fields("Employee", skip=("lft", "rgt", "old_parent"))
	data = {
		d.name: d
		for d in frappe.get_list(
			"Employee",
			filters={"name": ["in", names]},
			fields=["name"] + [df.fieldname for df in fields],
			limit_page_length=0,
		)
	} if names else {}
	rows = []
	for name in names:
		d = data.get(name) or {}
		rows.append([name] + [_cell_value(df, d.get(df.fieldname)) for df in fields])
	_write_table(ws, ["Employee Code"] + [df.label or df.fieldname for df in fields], rows)
