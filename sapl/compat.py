"""Differences between the HRMS versions Sapl supports (v15 and v16).

HRMS v16 renamed the "Interview Round" doctype to "Interview Type" (named by
`interview_type_name` instead of `round_name`) and the Interview field
`interview_round` to `interview_type`.
"""

import frappe


def interview_round_doctype() -> str:
	return "Interview Round" if frappe.db.exists("DocType", "Interview Round") else "Interview Type"


def interview_round_name_field() -> str:
	return "round_name" if interview_round_doctype() == "Interview Round" else "interview_type_name"


def interview_round_field() -> str:
	"""Field on Interview that links to the round / type."""
	return "interview_round" if frappe.db.has_column("Interview", "interview_round") else "interview_type"
