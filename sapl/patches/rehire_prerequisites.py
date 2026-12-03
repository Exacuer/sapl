"""Things that stopped an Employee from being created outside Employee Onboarding (rehire):

1. The Employee naming series SAPL.### had no counter, so the next ID was SAPL001 (taken).
   Start the counter after the highest existing SAPL number.
2. Server script "Map Field Emp Onboarding to Emp" loaded the onboarding unconditionally.
3. Server script "Job Offer PF" crashed when the applicant had no Job Opening.

Scripts are only rewritten while they still hold the original code, so later edits survive.
"""

import re

import frappe

ONBOARDING_SCRIPT = "Map Field Emp Onboarding to Emp"
OFFER_SCRIPT = "Job Offer PF"
OFFER_ORIGINAL = (
	'ja_data = frappe.db.get_value("Job Applicant", doc.job_applicant, ["*"], as_dict=True)\n'
	'job_opening_data = frappe.db.get_value("Job Opening", ja_data.job_title, ["*"], as_dict=True)\n'
	"\n"
	"if job_opening_data.location:\n"
	"    doc.custom_location = job_opening_data.location\n"
	"    doc.custom_profile_description = job_opening_data.description"
)
OFFER_GUARDED = (
	'job_title = frappe.db.get_value("Job Applicant", doc.job_applicant, "job_title")\n'
	'job_opening_data = frappe.db.get_value("Job Opening", job_title, ["location", "description"], as_dict=True) if job_title else None\n'
	"\n"
	"if job_opening_data and job_opening_data.location:\n"
	"    doc.custom_location = job_opening_data.location\n"
	"    doc.custom_profile_description = job_opening_data.description"
)


def execute():
	fix_series("SAPL")
	guard_onboarding_script()
	guard_offer_script()


def fix_series(prefix):
	numbers = [
		int(m.group(1))
		for name in frappe.get_all("Employee", filters={"name": ["like", f"{prefix}%"]}, pluck="name")
		if (m := re.fullmatch(rf"{prefix}(\d+)", name))
	]
	highest = max(numbers, default=0)
	current = frappe.db.get_value("Series", prefix, "current", order_by="name")
	if current is None:
		frappe.db.sql("INSERT INTO `tabSeries` (`name`, `current`) VALUES (%s, %s)", (prefix, highest))
	elif int(current) < highest:
		frappe.db.sql("UPDATE `tabSeries` SET `current` = %s WHERE `name` = %s", (highest, prefix))


def guard_onboarding_script():
	if not frappe.db.exists("Server Script", ONBOARDING_SCRIPT):
		return
	script = frappe.db.get_value("Server Script", ONBOARDING_SCRIPT, "script")
	if script.lstrip().startswith("if doc.custom_employee_onboarding"):
		return
	body = "\n".join(("    " + line) if line.strip() else line for line in script.splitlines())
	guarded = "# Only Employees created from an Employee Onboarding (not rehires)\nif doc.custom_employee_onboarding:\n" + body
	frappe.db.set_value("Server Script", ONBOARDING_SCRIPT, "script", guarded)


def guard_offer_script():
	if not frappe.db.exists("Server Script", OFFER_SCRIPT):
		return
	script = frappe.db.get_value("Server Script", OFFER_SCRIPT, "script")
	if script.strip() == OFFER_ORIGINAL:
		frappe.db.set_value("Server Script", OFFER_SCRIPT, "script", OFFER_GUARDED)
