"""Data for the desk Organizational Chart page (see public/js/organizational_chart.js)."""

from __future__ import annotations

import re

import frappe


@frappe.whitelist()
def get_org_chart_data(company: str | None = None) -> list[dict]:
	"""All active employees with their manager link; the client builds the tree."""
	filters = {"status": "Active"}
	if company:
		filters["company"] = company

	employees = frappe.get_list(
		"Employee",
		filters=filters,
		fields=[
			"name as id",
			"employee_name as name",
			"designation",
			"department",
			"image",
			"reports_to",
			"company",
		],
		order_by="employee_name asc",
		limit_page_length=0,
	)

	# "Software Support - SAPL" -> "Software Support"
	abbrs = {}
	for emp in employees:
		if emp.department:
			abbr = abbrs.setdefault(
				emp.company, frappe.get_cached_value("Company", emp.company, "abbr")
			)
			if abbr:
				emp.department = re.sub(rf"\s*-\s*{re.escape(abbr)}$", "", emp.department)
	return employees
