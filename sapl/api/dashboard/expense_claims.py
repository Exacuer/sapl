"""Expense Claims dashboard APIs."""

from __future__ import annotations

import frappe

from sapl.api.dashboard.common import (
	between,
	distinct_values,
	month_bounds,
	month_options,
	parse_filters,
	period_bounds,
	run_chart,
	with_colors,
	year_options,
)


@frappe.whitelist()
def get_filter_options():
	return {
		"departments": frappe.get_all(
			"Department", pluck="name", order_by="name", limit_page_length=200
		),
		"statuses": ["Draft", "Unpaid", "Paid", "Rejected"],
		"years": year_options(("Expense Claim", "creation"), ("Employee Advance", "creation")),
		"months": month_options(),
		"expense_types": frappe.get_all("Expense Claim Type", pluck="name", order_by="name")
		if frappe.db.exists("DocType", "Expense Claim Type")
		else [],
		"advance_statuses": distinct_values("Employee Advance", "status"),
		"employees": frappe.get_all(
			"Employee",
			filters={"status": "Active"},
			fields=["name as value", "employee_name as label"],
			order_by="employee_name asc",
			limit_page_length=1000,
		),
	}


def _claim_filters(filters: dict) -> dict:
	"""Expense Claim filters: Year / Month (default this month), Department,
	Approval Status / Status and Employee."""
	base = {"creation": between(period_bounds(filters, month_bounds()), datetime_field=True)}
	if filters.get("department") and frappe.db.has_column("Expense Claim", "department"):
		base["department"] = filters["department"]
	if filters.get("approval_status"):
		base["approval_status"] = filters["approval_status"]
	elif filters.get("status") and frappe.db.has_column("Expense Claim", "status"):
		base["status"] = filters["status"]
	if filters.get("employee"):
		base["employee"] = filters["employee"]
	if filters.get("expense_type"):
		parents = frappe.get_all(
			"Expense Claim Detail",
			filters={"expense_type": filters["expense_type"], "parenttype": "Expense Claim"},
			pluck="parent",
			distinct=True,
		)
		base["name"] = ["in", parents or ["__none__"]]
	return base


def _metrics(filters: dict) -> dict:
	base = _claim_filters(filters)
	total_amount = 0
	if frappe.db.has_column("Expense Claim", "total_claimed_amount"):
		total_amount = frappe.db.get_value("Expense Claim", base, "sum(total_claimed_amount)") or 0
	return {
		"total_claims": frappe.db.count("Expense Claim", base),
		"approved": frappe.db.count("Expense Claim", {**base, "approval_status": "Approved"}),
		"rejected": frappe.db.count("Expense Claim", {**base, "approval_status": "Rejected"}),
		"draft": frappe.db.count("Expense Claim", {**base, "approval_status": "Draft"}),
		"total_amount": total_amount,
	}


def _by_type(filters: dict) -> list[dict]:
	if not frappe.db.exists("DocType", "Expense Claim Detail"):
		return []
	claims = frappe.get_all("Expense Claim", filters=_claim_filters(filters), pluck="name")
	if not claims:
		return []
	type_condition = ""
	values = {"claims": tuple(claims)}
	if filters.get("expense_type"):
		type_condition = "AND d.expense_type = %(expense_type)s"
		values["expense_type"] = filters["expense_type"]
	rows = frappe.db.sql(
		f"""
		SELECT COALESCE(d.expense_type, 'Other') as name, COUNT(d.name) as value,
			SUM(IFNULL(d.amount, 0)) as amount
		FROM `tabExpense Claim Detail` d
		WHERE d.parenttype = 'Expense Claim' AND d.parent IN %(claims)s {type_condition}
		GROUP BY d.expense_type
		ORDER BY value DESC
		LIMIT 15
		""",
		values,
		as_dict=True,
	)
	return with_colors(rows)


def _by_department(filters: dict) -> list[dict]:
	if not frappe.db.has_column("Expense Claim", "department"):
		return []
	rows = frappe.get_all(
		"Expense Claim",
		filters=_claim_filters(filters),
		fields=["department", "count(name) as value"],
		group_by="department",
		order_by="value desc",
		limit_page_length=15,
	)
	return with_colors([{"name": r.department or "Not Set", "value": r.value} for r in rows])


def _by_status(filters: dict) -> list[dict]:
	m = _metrics({k: v for k, v in filters.items() if k != "approval_status"})
	return with_colors(
		[
			{"name": "Draft", "value": m["draft"]},
			{"name": "Approved", "value": m["approved"]},
			{"name": "Rejected", "value": m["rejected"]},
		]
	)


def _advance_status(filters: dict) -> list[dict]:
	"""Employee Advances by status: Year / Month, Department, Employee."""
	if not frappe.db.exists("DocType", "Employee Advance"):
		return []
	adv_filters = {"creation": between(period_bounds(filters, month_bounds()), datetime_field=True)}
	if filters.get("department") and frappe.db.has_column("Employee Advance", "department"):
		adv_filters["department"] = filters["department"]
	if filters.get("employee"):
		adv_filters["employee"] = filters["employee"]
	rows = frappe.get_all(
		"Employee Advance",
		filters=adv_filters,
		fields=["status", "count(name) as value"],
		group_by="status",
	)
	return with_colors([{"name": r.status or "Other", "value": r.value} for r in rows])


def _recent(filters: dict) -> list[dict]:
	return frappe.get_all(
		"Expense Claim",
		filters=_claim_filters(filters),
		fields=[
			"name",
			"employee",
			"employee_name",
			"approval_status",
			"status",
			"total_claimed_amount",
			"posting_date",
			"department",
		],
		order_by="modified desc",
		limit_page_length=25,
	)


# Each chart is built from the raw (parsed) filters so it can be fetched on
# its own with chart-specific filters via `get_chart`.
CHARTS = {
	"by_type": _by_type,
	"by_department": _by_department,
	"by_status": _by_status,
	"advance_status": _advance_status,
	"recent": _recent,
}


@frappe.whitelist()
def get_chart(chart: str, filters=None):
	return run_chart(CHARTS, chart, filters)


@frappe.whitelist()
def get_dashboard(filters=None):
	filters = parse_filters(filters)
	return {
		"metrics": _metrics(filters),
		**{key: build(filters) for key, build in CHARTS.items()},
	}
