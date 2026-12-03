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


def save_standard_web_form(doc):
	"""Save a web form shipped by another app (e.g. HRMS job-application).

	Frappe refuses to edit a Standard Web Form outside developer mode unless the
	save happens during install / patch / fixtures, so production migrates
	(after_migrate) failed. These saves are set-up code, so flag them as such.
	"""
	previous = frappe.flags.in_patch
	frappe.flags.in_patch = True
	try:
		doc.save(ignore_permissions=True)
	finally:
		frappe.flags.in_patch = previous


def sell_qty_kwarg(make_sales_invoice) -> dict:
	"""ERPNext v16 added a required `sell_qty` to assets' make_sales_invoice (v15 has none)."""
	import inspect

	return {"sell_qty": 1} if "sell_qty" in inspect.signature(make_sales_invoice).parameters else {}


def asset_cost_field() -> str:
	"""Asset purchase cost column: gross_purchase_amount (v15) / net_purchase_amount (v16)."""
	return "gross_purchase_amount" if frappe.db.has_column("Asset", "gross_purchase_amount") else "net_purchase_amount"


def asset_cost(asset_doc):
	return asset_doc.get("gross_purchase_amount") or asset_doc.get("net_purchase_amount")
