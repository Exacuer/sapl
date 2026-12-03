"""Rehire / rejoining of an employee who has left.

Flow (option "new linked profile"):
1. On a Left employee, "Rehire Employee" creates a new Job Applicant and a draft Job Offer
   (custom_rehire_of = old employee). The applicant is new because HRMS allows one
   Job Offer per applicant.
2. The offer goes through the normal offer process (submit, Accepted).
3. "Create Rehire Employee" on the accepted offer (or HRMS's own "Create Employee")
   creates a NEW Employee with a new ID from the naming series. Personal, contact,
   statutory and bank details, education and external work history are copied from the
   old record; employment details come from the offer.
4. The old Employee is never written to: its tenure, separation, payroll and statutory
   data stay as they were. The new record links back through custom_previous_employee,
   and both show the full Employment History (the chain of linked records).
"""

import frappe
from frappe import _
from frappe.utils import getdate, today

# Personal / contact / statutory / bank details carried over to the new profile
PERSONAL_FIELDS = (
	# identity
	"salutation", "first_name", "middle_name", "last_name", "gender", "date_of_birth", "image",
	"marital_status", "blood_group", "family_background", "health_details", "date_of_retirement",
	"custom_caste_category", "custom_father_name", "custom_mother_name", "custom_spouse_name",
	"custom_marriage_date", "custom_country_of_birth", "custom_state_of_birth", "custom_place_of_birth",
	"custom_height", "custom_weight", "custom_identification_mark1", "custom_identification_mark_2",
	"custom_extra_curricular_interest__hobbies",
	# contact and address
	"cell_number", "personal_email", "custom_mobile_number", "custom_primary_mobile_number",
	"current_address", "current_accommodation_type", "permanent_address", "permanent_accommodation_type",
	"custom_pin_code",
	# emergency contacts
	"person_to_be_contacted", "emergency_phone_number", "relation", "custom_emergency_contact_name_2",
	"custom_emergency_phone_number_2", "custom_relation_2", "custom_emergency_contact_address",
	"custom_emergency_contact_postalcode",
	# statutory
	"pan_number", "custom_aadhar_card_no", "provident_fund_account", "custom_nps__pran_no",
	"custom_voluntory_pf_percentage_",
	# passport
	"custom_passport", "passport_number", "valid_upto", "date_of_issue", "place_of_issue",
	# bank
	"salary_mode", "bank_name", "bank_ac_no", "iban", "ifsc_code", "micr_code",
	"custom_other_bank_name", "custom_other_bank_ac_no", "custom_other_bank_ifsc_code",
	"custom_name_on_other_bank_account",
	# insurance
	"custom_health_insurance", "custom_health_insurance_provider", "health_insurance_provider",
	"health_insurance_no", "custom_medical_policy_provider", "custom_premium_per_year",
)
PERSONAL_TABLES = ("education", "external_work_history")

# Employment details taken from the rehire Job Offer: offer field -> employee field
OFFER_FIELDS = {
	"designation": "designation",
	"custom_department": "department",
	"company": "company",
	"custom_date_of_joining": "date_of_joining",
	"custom_reports_to": "reports_to",
	"custom_branch": "branch",
	"custom_company_email": "company_email",
}


# ---------------------------------------------------------------- step 1: offer


@frappe.whitelist()
def get_rehire_status(employee):
	"""Open rehire offer / employee already created from this record, for the form buttons."""
	frappe.has_permission("Employee", "read", employee, throw=True)
	rehired_as = frappe.db.get_value(
		"Employee", {"custom_previous_employee": employee}, ["name", "employee_name", "status"], as_dict=True
	)
	offer = frappe.db.get_value(
		"Job Offer",
		{"custom_rehire_of": employee, "docstatus": ["<", 2]},
		["name", "status", "docstatus"],
		as_dict=True,
		order_by="creation desc",
	)
	if offer and rehired_as and frappe.db.get_value("Employee", rehired_as.name, "custom_rehire_job_offer") == offer.name:
		offer = None  # already used
	return {"rehired_as": rehired_as, "open_offer": offer}


@frappe.whitelist()
def create_rehire_offer(employee, values):
	"""Create the Job Applicant + draft Job Offer for rehiring a Left employee."""
	values = frappe._dict(frappe.parse_json(values))
	frappe.has_permission("Job Offer", "create", throw=True)
	old = frappe.get_doc("Employee", employee)
	old.check_permission("read")

	if old.status != "Left":
		frappe.throw(_("Only employees with status Left can be rehired. {0} is {1}.").format(old.name, old.status))
	if old.relieving_date and values.date_of_joining and getdate(values.date_of_joining) <= getdate(old.relieving_date):
		frappe.throw(
			_("New Date of Joining must be after the previous Relieving Date {0}").format(
				frappe.format(old.relieving_date, {"fieldtype": "Date"})
			)
		)
	status = get_rehire_status(employee)
	if status["rehired_as"] and status["rehired_as"].status != "Left":
		frappe.throw(
			_("{0} has already been rehired as {1}").format(old.name, frappe.bold(status["rehired_as"].name))
		)
	if status["open_offer"]:
		frappe.throw(
			_("A rehire offer is already open: {0}").format(
				frappe.utils.get_link_to_form("Job Offer", status["open_offer"].name)
			)
		)

	email = values.email or old.personal_email or old.company_email or old.prefered_email
	if not email:
		frappe.throw(_("Enter an email address for the rehire offer"))

	applicant = frappe.new_doc("Job Applicant")
	applicant.update(
		{
			"applicant_name": old.employee_name,
			"email_id": email,
			"phone_number": old.cell_number or old.get("custom_mobile_number"),
			"job_title": values.job_opening,
			"designation": values.designation,
		}
	)
	# Name parts are mandatory custom fields here (a server script builds applicant_name from them)
	salutation = {"Mr": "Mr.", "Mrs": "Mrs.", "Ms": "Ms.", "Miss": "Ms.", "Madam": "Mrs."}.get(
		(old.salutation or "").rstrip("."), "Ms." if old.gender == "Female" else "Mr."
	)
	for field, value in (
		("custom_salutation", salutation),
		("custom_first_name", old.first_name),
		("custom_middle_name", old.middle_name),
		("custom_last_name", old.last_name or "-"),
	):
		if applicant.meta.has_field(field):
			applicant.set(field, value)
	if applicant.meta.has_field("custom_accept_disclaimer"):
		applicant.custom_accept_disclaimer = 1  # existing employee, not a web application
	applicant.insert()
	applicant.add_comment("Info", _("Rehire of former employee {0}").format(old.name))

	offer = frappe.new_doc("Job Offer")
	offer.update(
		{
			"job_applicant": applicant.name,
			"applicant_name": old.employee_name,
			"applicant_email": email,
			"offer_date": today(),
			"designation": values.designation,
			"custom_department": values.department,
			"company": values.company or old.company,
			"custom_date_of_joining": values.date_of_joining,
			"custom_location": values.branch,
			"custom_branch": values.branch,
			"custom_company_email": values.company_email,
			"custom_reports_to": values.reports_to,
			"custom_rehire_of": old.name,
		}
	)
	if values.reports_to:
		offer.custom_manager_name = frappe.db.get_value("Employee", values.reports_to, "employee_name")
		offer.custom_manager_designation = frappe.db.get_value("Employee", values.reports_to, "designation")
	if old.current_address or old.permanent_address:
		offer.custom_applicant_address = old.current_address or old.permanent_address
	offer.insert()
	return offer.name


# ---------------------------------------------------------------- step 2: employee


@frappe.whitelist()
def create_rehire_employee(job_offer):
	"""Create the new Employee from an accepted rehire Job Offer."""
	offer = frappe.get_doc("Job Offer", job_offer)
	offer.check_permission("read")
	frappe.has_permission("Employee", "create", throw=True)
	if not offer.get("custom_rehire_of"):
		frappe.throw(_("{0} is not a rehire offer").format(offer.name))
	if offer.docstatus != 1 or offer.status != "Accepted":
		frappe.throw(_("Submit the Job Offer with status Accepted first"))
	existing = frappe.db.get_value("Employee", {"custom_rehire_job_offer": offer.name})
	if existing:
		return existing

	from hrms.hr.doctype.job_offer.job_offer import make_employee

	emp = make_employee(offer.name)
	emp.status = "Active"
	emp.insert()
	return emp.name


def apply_rehire(doc, method=None):
	"""Employee before_insert: fill a rehired employee's profile from the previous record.

	Works for "Create Rehire Employee" and for HRMS's own "Create Employee" on the offer."""
	offer = None
	if doc.get("job_applicant"):
		offer = frappe.db.get_value(
			"Job Offer",
			{"job_applicant": doc.job_applicant, "docstatus": 1, "custom_rehire_of": ["is", "set"]},
			["name", "custom_rehire_of", *OFFER_FIELDS],
			as_dict=True,
		)
	if not offer:
		return

	old = frappe.get_doc("Employee", offer.custom_rehire_of)
	for field in PERSONAL_FIELDS:
		if doc.meta.has_field(field) and old.get(field) not in (None, "") and doc.get(field) in (None, "", 0):
			doc.set(field, old.get(field))
	# The name is the person's, as on the previous record (make_employee puts the whole
	# applicant name in first_name)
	for field in ("first_name", "middle_name", "last_name"):
		doc.set(field, old.get(field))
	for table in PERSONAL_TABLES:
		if doc.meta.has_field(table) and not doc.get(table):
			for row in old.get(table):
				doc.append(table, {k: v for k, v in row.as_dict().items() if k not in frappe.model.default_fields})

	for offer_field, emp_field in OFFER_FIELDS.items():
		if offer.get(offer_field):
			doc.set(emp_field, offer.get(offer_field))
	if not doc.date_of_joining:
		frappe.throw(_("Set the Date of Joining on Job Offer {0}").format(offer.name))

	# A new tenure: nothing from the old exit carries over
	for field in ("relieving_date", "resignation_letter_date", "reason_for_leaving", "held_on",
				  "new_workplace", "feedback", "user_id", "attendance_device_id"):
		if doc.meta.has_field(field):
			doc.set(field, None)
	doc.status = "Active"
	doc.custom_is_rehire = 1
	doc.custom_previous_employee = old.name
	doc.custom_rehire_job_offer = offer.name


def after_insert(doc, method=None):
	if doc.get("custom_previous_employee"):
		doc.add_comment(
			"Info",
			_("Rehired. Previous employment: {0} ({1} to {2})").format(
				doc.custom_previous_employee,
				frappe.format(frappe.db.get_value("Employee", doc.custom_previous_employee, "date_of_joining"), {"fieldtype": "Date"}),
				frappe.format(frappe.db.get_value("Employee", doc.custom_previous_employee, "relieving_date"), {"fieldtype": "Date"}),
			),
		)


def validate(doc, method=None):
	"""The link to the previous record is set once, at creation."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if before and before.get("custom_previous_employee") != doc.get("custom_previous_employee"):
		doc.custom_previous_employee = before.get("custom_previous_employee")
		doc.custom_is_rehire = before.get("custom_is_rehire")


# ---------------------------------------------------------------- history


@frappe.whitelist()
def get_employment_history(employee):
	"""Every tenure of this person: the chain of records linked by custom_previous_employee."""
	frappe.has_permission("Employee", "read", employee, throw=True)

	# Walk back to the first tenure, then forward through rehires
	first, seen = employee, {employee}
	while True:
		prev = frappe.db.get_value("Employee", first, "custom_previous_employee")
		if not prev or prev in seen:
			break
		seen.add(prev)
		first = prev
	chain, current, seen = [], first, set()
	while current and current not in seen:
		seen.add(current)
		chain.append(current)
		current = frappe.db.get_value("Employee", {"custom_previous_employee": current}, "name")
	if len(chain) < 2:
		return []

	fields = ["name", "employee_name", "status", "date_of_joining", "relieving_date", "designation",
			  "department", "branch", "reason_for_leaving", "custom_rehire_job_offer", "company"]
	rows = []
	for name in chain:
		r = frappe.db.get_value("Employee", name, fields, as_dict=True)
		r.separation = frappe.db.get_value(
			"Employee Separation", {"employee": name, "docstatus": ["<", 2]}, "name", order_by="creation desc"
		)
		end = r.relieving_date or today()
		r.tenure = _tenure(r.date_of_joining, end) if r.date_of_joining else ""
		r.current = name == employee
		rows.append(r)
	return rows


def _tenure(start, end):
	from dateutil.relativedelta import relativedelta

	if getdate(start) > getdate(end):
		return _("Joins {0}").format(frappe.format(start, {"fieldtype": "Date"}))
	d = relativedelta(getdate(end), getdate(start))
	parts = []
	if d.years:
		parts.append(_("{0} yr").format(d.years))
	if d.months:
		parts.append(_("{0} mo").format(d.months))
	return " ".join(parts) or _("{0} days").format((getdate(end) - getdate(start)).days)
