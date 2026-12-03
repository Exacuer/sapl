"""Home overview — existing Sapl HR dashboard KPIs."""

from __future__ import annotations

import frappe
from frappe.utils import today

from sapl.api.dashboard.common import (
	between,
	distinct_values,
	employee_base_filters,
	employee_location_field,
	month_options,
	period_bounds,
	run_chart,
	with_colors,
	year_options,
)


def _department_health(filters: dict) -> list[dict]:
	"""Active employees per department; Location / Gender / Designation /
	Employment Type narrow it."""
	emp_filters = employee_base_filters({k: v for k, v in filters.items() if k != "department"})
	emp_filters["department"] = ["is", "set"]
	rows = frappe.get_all(
		"Employee",
		filters=emp_filters,
		fields=["department as name", "count(name) as value"],
		group_by="department",
		order_by="value desc",
	)
	return with_colors(rows)


def _recent_leaves(filters: dict) -> list[dict]:
	"""Latest Leave Applications; Year / Month on the leave start date."""
	leave_filters = {}
	bounds = period_bounds(filters)
	if bounds:
		leave_filters["from_date"] = between(bounds)
	for key in ("leave_type", "status", "department"):
		if filters.get(key):
			leave_filters[key] = filters[key]
	return frappe.get_all(
		"Leave Application",
		filters=leave_filters,
		fields=["name", "employee_name", "leave_type", "from_date", "to_date", "status"],
		order_by="modified desc",
		limit_page_length=8,
	)


# Each chart is built from the raw filters so it can be fetched on its own
# with chart-specific filters via `get_chart`.
CHARTS = {
	"department_health": _department_health,
	"recent_leaves": _recent_leaves,
}


@frappe.whitelist()
def get_chart(chart: str, filters=None):
	return run_chart(CHARTS, chart, filters)


@frappe.whitelist()
def get_filter_options():
	loc_field = employee_location_field()
	return {
		"locations": distinct_values("Employee", loc_field) if loc_field else [],
		"genders": frappe.get_all("Gender", pluck="name", order_by="name"),
		"designations": frappe.get_all("Designation", pluck="name", order_by="name", limit_page_length=200),
		"employment_types": distinct_values("Employee", "employment_type"),
		"departments": frappe.get_all("Department", pluck="name", order_by="name", limit_page_length=200),
		"leave_types": frappe.get_all("Leave Type", pluck="name", order_by="name"),
		"leave_statuses": ["Open", "Approved", "Rejected", "Cancelled"],
		"years": year_options(("Leave Application", "from_date")),
		"months": month_options(),
	}


@frappe.whitelist()
def get_dashboard():
	total_employees = frappe.db.count("Employee", {"status": "Active"})
	on_leave = frappe.db.count(
		"Leave Application",
		{
			"status": "Approved",
			"from_date": ["<=", today()],
			"to_date": [">=", today()],
		},
	)
	pending_leaves = frappe.db.count("Leave Application", {"status": "Open"})
	pending_expenses = frappe.db.count("Expense Claim", {"approval_status": "Draft"})

	present = max((total_employees or 0) - (on_leave or 0), 0)
	attendance_rate = (
		round((present / total_employees) * 100) if total_employees else 0
	)

	return {
		"metrics": {
			"total_employees": total_employees,
			"present_today": present,
			"on_leave": on_leave,
			"pending_leaves": pending_leaves,
			"pending_expenses": pending_expenses,
			"total_pending": (pending_leaves or 0) + (pending_expenses or 0),
			"attendance_rate": attendance_rate,
		},
		**{key: build({}) for key, build in CHARTS.items()},
	}
