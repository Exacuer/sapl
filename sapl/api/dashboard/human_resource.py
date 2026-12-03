"""Human Resource dashboard APIs."""

from __future__ import annotations

import frappe
from frappe.utils import add_months, getdate, today

from sapl.api.dashboard.common import (
	LOCATIONS,
	between,
	distinct_values,
	employee_base_filters,
	employee_location_field,
	group_count,
	month_bounds,
	month_options,
	next_month_bounds,
	parse_filters,
	period_bounds,
	quarter_bounds,
	run_chart,
	with_colors,
	year_bounds,
	year_options,
)


@frappe.whitelist()
def get_filter_options():
	loc_field = employee_location_field()
	locations = list(LOCATIONS)
	if loc_field:
		existing = [
			r[0]
			for r in frappe.db.sql(
				f"""
				SELECT DISTINCT `{loc_field}`
				FROM `tabEmployee`
				WHERE IFNULL(`{loc_field}`, '') != ''
				ORDER BY `{loc_field}`
				"""
			)
		]
		for loc in existing:
			if loc not in locations:
				locations.append(loc)

	return {
		"locations": locations,
		"genders": frappe.get_all("Gender", pluck="name", order_by="name")
		or ["Male", "Female", "Others"],
		"departments": frappe.get_all(
			"Department", pluck="name", order_by="name", limit_page_length=200
		),
		"designations": frappe.get_all(
			"Designation", pluck="name", order_by="name", limit_page_length=200
		),
		"employment_types": distinct_values("Employee", "employment_type"),
		"years": year_options(("Employee", "date_of_joining"), ("Employee", "relieving_date")),
		"months": month_options(),
		"leave_types": frappe.get_all("Leave Type", pluck="name", order_by="name"),
		"approval_statuses": ["Approved", "Pending"],
	}


def _no_status(emp_filters: dict) -> dict:
	return {k: v for k, v in emp_filters.items() if k != "status"}


def _employees_by(field: str | None, filters: dict) -> list[dict]:
	if not field or not frappe.db.has_column("Employee", field):
		return []
	return with_colors(group_count("Employee", field, employee_base_filters(filters)))


def _designation_pyramid(filters: dict) -> list[dict]:
	return sorted(_employees_by("designation", filters), key=lambda r: r["value"], reverse=True)


def _employee_list(filters: dict, date_field: str, bounds: tuple, ascending=False) -> list[dict]:
	"""Employees whose `date_field` (joining / relieving) falls in `bounds`."""
	loc_field = employee_location_field()
	emp_filters = _no_status(employee_base_filters(filters))
	if date_field == "date_of_joining":
		emp_filters["status"] = ["in", ["Active", "Inactive", "Left", "Suspended"]]
	emp_filters[date_field] = between(bounds)
	fields = _employee_list_fields(loc_field)
	if date_field not in fields:
		fields.append(date_field)
	rows = frappe.get_all(
		"Employee",
		filters=emp_filters,
		fields=fields,
		order_by=f"{date_field} {'asc' if ascending else 'desc'}",
		limit_page_length=100,
	)
	_attach_manager_names(rows)
	for r in rows:
		r["location"] = r.get(loc_field) if loc_field else None
	return rows


def _with_progress(rows: list[dict], date_field: str, done: str, upcoming: str, filters: dict) -> list[dict]:
	"""Tag each row Joined / Yet to Join (or Left / Will Leave) against today; optional `progress` filter."""
	now = getdate(today())
	for r in rows:
		r["progress"] = done if r.get(date_field) and getdate(r[date_field]) <= now else upcoming
	if filters.get("progress"):
		rows = [r for r in rows if r["progress"] == filters["progress"]]
	return rows


def _new_joiners(filters: dict) -> list[dict]:
	rows = _employee_list(filters, "date_of_joining", period_bounds(filters, month_bounds()))
	return _with_progress(rows, "date_of_joining", "Joined", "Yet to Join", filters)


def _leavers(filters: dict) -> list[dict]:
	rows = _employee_list(filters, "relieving_date", period_bounds(filters, month_bounds()))
	return _with_progress(rows, "relieving_date", "Left", "Will Leave", filters)


def _next_month_joiners(filters: dict) -> list[dict]:
	rows = _employee_list(filters, "date_of_joining", next_month_bounds(), ascending=True)
	return _with_progress(rows, "date_of_joining", "Joined", "Yet to Join", {})


def _next_month_leavers(filters: dict) -> list[dict]:
	rows = _employee_list(filters, "relieving_date", next_month_bounds(), ascending=True)
	return _with_progress(rows, "relieving_date", "Left", "Will Leave", {})


def _employee_sql_conditions(filters: dict) -> tuple[list[str], dict]:
	"""SQL version of employee_base_filters (without status)."""
	conditions, values = [], {}
	for key, value in _no_status(employee_base_filters(filters)).items():
		conditions.append(f"`{key}` = %({key})s")
		values[key] = value
	return conditions, values


def _hiring_vs_attrition(filters: dict) -> list[dict]:
	"""Joiners vs leavers per month: last 6 months, or the 12 months of a Year."""
	conditions, values = _employee_sql_conditions(filters)
	extra = "".join(f" AND {c}" for c in conditions)
	if filters.get("year"):
		year = int(filters["year"])
		months = [f"{year}-{m:02d}" for m in range(1, 13)]
	else:
		this_month = getdate(today())
		months = [add_months(this_month, -i).strftime("%Y-%m") for i in range(5, -1, -1)]

	def per_month(date_field):
		values["months"] = tuple(months)
		return dict(
			frappe.db.sql(
				f"""
				SELECT DATE_FORMAT(`{date_field}`, '%%Y-%%m'), COUNT(name)
				FROM `tabEmployee`
				WHERE DATE_FORMAT(`{date_field}`, '%%Y-%%m') IN %(months)s{extra}
				GROUP BY 1
				""",
				values,
			)
		)

	joiners, leavers = per_month("date_of_joining"), per_month("relieving_date")
	return [{"name": m, "joiners": joiners.get(m, 0), "leavers": leavers.get(m, 0)} for m in months]


def _by_age(filters: dict) -> list[dict]:
	if not frappe.db.has_column("Employee", "date_of_birth"):
		return []
	conditions, values = _employee_sql_conditions(filters)
	values["status"] = employee_base_filters(filters)["status"]
	extra = "".join(f" AND {c}" for c in conditions)
	return with_colors(
		frappe.db.sql(
			f"""
			SELECT band as name, COUNT(*) as value FROM (
				SELECT CASE
					WHEN age < 25 THEN '<25'
					WHEN age < 30 THEN '25-30'
					WHEN age < 35 THEN '30-35'
					WHEN age < 40 THEN '35-40'
					WHEN age < 45 THEN '40-45'
					WHEN age < 50 THEN '45-50'
					WHEN age < 55 THEN '50-55'
					ELSE '55+'
				END as band
				FROM (
					SELECT TIMESTAMPDIFF(YEAR, date_of_birth, CURDATE()) AS age
					FROM `tabEmployee`
					WHERE status = %(status)s AND date_of_birth IS NOT NULL{extra}
				) e
			) t
			GROUP BY band
			ORDER BY FIELD(band, '<25', '25-30', '30-35', '35-40', '40-45', '45-50', '50-55', '55+')
			""",
			values,
			as_dict=True,
		)
	)


def _by_gender(filters: dict) -> list[dict]:
	"""Male, Female and Others (every other value, e.g. "Male / Female", is counted as Others)."""
	counts = {"Male": 0, "Female": 0, "Others": 0}
	for row in _employees_by("gender", filters):
		key = row["name"] if row["name"] in ("Male", "Female") else "Others"
		counts[key] += row["value"]
	return with_colors([{"name": k, "value": v} for k, v in counts.items() if v or k != "Others"])


# Each chart is built from the raw (parsed) filters so it can be fetched on
# its own with chart-specific filters via `get_chart`.
CHARTS = {
	"designation_pyramid": _designation_pyramid,
	"hiring_vs_attrition": _hiring_vs_attrition,
	"by_age": _by_age,
	"by_gender": _by_gender,
	"by_type": lambda f: _employees_by("employment_type", f),
	"by_branch": lambda f: _employees_by("branch", f),
	"by_location": lambda f: _employees_by(employee_location_field(), f),
	"by_department": lambda f: _employees_by("department", f),
	"by_designation": lambda f: _employees_by("designation", f),
	"new_joiners": _new_joiners,
	"leavers": _leavers,
	"long_leaves": lambda f: _long_leaves(employee_base_filters(f), f),
	"next_month_joiners": _next_month_joiners,
	"next_month_leavers": _next_month_leavers,
}


@frappe.whitelist()
def get_chart(chart: str, filters=None):
	return run_chart(CHARTS, chart, filters)


@frappe.whitelist()
def get_dashboard(filters=None):
	filters = parse_filters(filters)
	emp_filters = employee_base_filters(filters)
	charts = {key: build(filters) for key, build in CHARTS.items()}

	y_start, y_end = year_bounds()
	q_start, q_end = quarter_bounds()
	base_no_status = _no_status(emp_filters)

	def count_in(date_field, start, end):
		return frappe.db.count(
			"Employee", {**base_no_status, date_field: ["between", [str(start), str(end)]]}
		)

	today_s = today()
	on_leave_today = frappe.db.count(
		"Leave Application",
		{"status": "Approved", "from_date": ["<=", today_s], "to_date": [">=", today_s]},
	)
	pending_leaves = frappe.db.count("Leave Application", {"status": "Open"})
	pending_expenses = frappe.db.count("Expense Claim", {"approval_status": "Draft"})

	return {
		"metrics": {
			"current_employees": frappe.db.count("Employee", emp_filters),
			"new_joiners": len(charts["new_joiners"]),
			"joined": sum(1 for r in charts["new_joiners"] if r["progress"] == "Joined"),
			"will_join": sum(1 for r in charts["new_joiners"] if r["progress"] == "Yet to Join"),
			"leavers": len(charts["leavers"]),
			"left": sum(1 for r in charts["leavers"] if r["progress"] == "Left"),
			"will_leave": sum(1 for r in charts["leavers"] if r["progress"] == "Will Leave"),
			"long_leaves": len(charts["long_leaves"]),
			"next_month_joiners": len(charts["next_month_joiners"]),
			"next_month_leavers": len(charts["next_month_leavers"]),
			"new_hires_year": count_in("date_of_joining", y_start, y_end),
			"exits_year": count_in("relieving_date", y_start, y_end),
			"joining_quarter": count_in("date_of_joining", q_start, q_end),
			"relieving_quarter": count_in("relieving_date", q_start, q_end),
			"on_leave_today": on_leave_today,
			"pending_leaves": pending_leaves,
			"pending_expenses": pending_expenses,
		},
		**charts,
		# Kept for existing consumers of the old response shape
		"distribution": {
			"location": charts["by_location"],
			"gender": charts["by_gender"],
			"department": charts["by_department"],
			"designation": charts["by_designation"],
		},
		"holiday_lists": frappe.get_all(
			"Holiday List",
			fields=["name", "from_date", "to_date", "total_holidays"],
			order_by="modified desc",
			limit_page_length=10,
		),
		"actions": {
			"holiday_list_url": "/app/holiday-list",
			"policy_upload_url": "/app/file",
		},
	}


def _employee_list_fields(loc_field):
	fields = [
		"name",
		"employee_name",
		"date_of_joining",
		"designation",
		"department",
		"reports_to",
		"status",
	]
	if loc_field:
		fields.append(loc_field)
	if frappe.db.has_column("Employee", "branch") and "branch" not in fields:
		fields.append("branch")
	return fields


def _attach_manager_names(rows):
	managers = {r.reports_to for r in rows if r.get("reports_to")}
	if not managers:
		for r in rows:
			r["manager"] = None
		return
	names = {
		d.name: d.employee_name
		for d in frappe.get_all(
			"Employee",
			filters={"name": ["in", list(managers)]},
			fields=["name", "employee_name"],
		)
	}
	for r in rows:
		r["manager"] = names.get(r.reports_to)


# A leave of this many days or more counts as a long leave (any leave type)
LONG_LEAVE_DAYS = 15


def _maternity_leave_types() -> list[str]:
	"""Leave Types configured on the site that are maternity leave."""
	return [n for n in frappe.get_all("Leave Type", pluck="name") if "matern" in n.lower()]


def _long_leaves(emp_filters: dict, filters: dict | None = None) -> list[dict]:
	"""Maternity and long leaves (>= LONG_LEAVE_DAYS) that are ongoing or upcoming.

	Source: Leave Application, approved or still pending approval; cancelled
	and rejected applications are excluded.
	"""
	filters = filters or {}
	today_s = str(getdate(today()))
	maternity = _maternity_leave_types()
	type_condition = "la.total_leave_days >= %(days)s"
	if maternity:
		type_condition = f"({type_condition} OR la.leave_type IN %(maternity)s)"
	if filters.get("leave_type"):
		type_condition += " AND la.leave_type = %(leave_type)s"
	if filters.get("approval_status"):
		type_condition += " AND la.status = %(approval)s"

	rows = frappe.db.sql(
		f"""
		SELECT la.name, la.employee, la.employee_name, la.leave_type,
			la.from_date, la.to_date, la.total_leave_days, la.status AS approval_status,
			e.department, e.designation
		FROM `tabLeave Application` la
		LEFT JOIN `tabEmployee` e ON e.name = la.employee
		WHERE la.docstatus < 2
			AND la.status IN ('Open', 'Approved')
			AND la.to_date >= %(today)s
			AND {type_condition}
		ORDER BY (la.from_date > %(today)s), la.from_date
		""",
		{
			"today": today_s,
			"days": LONG_LEAVE_DAYS,
			"maternity": tuple(maternity) or ("",),
			"leave_type": filters.get("leave_type"),
			# UI shows "Pending" for Leave Application status "Open"
			"approval": "Open" if filters.get("approval_status") == "Pending" else filters.get("approval_status"),
		},
		as_dict=True,
	)

	for r in rows:
		r["is_maternity"] = r.leave_type in maternity
		r["leave_state"] = "Upcoming" if str(r.from_date) > today_s else "On Leave"
		r["approval_status"] = "Pending" if r.approval_status == "Open" else r.approval_status

	loc_field = employee_location_field()
	needs_emp_filter = any(
		emp_filters.get(k) for k in ("gender", "department", "designation")
	) or (loc_field and emp_filters.get(loc_field))
	if not needs_emp_filter:
		return rows[:50]

	emp_names = {r.employee for r in rows}
	if not emp_names:
		return []
	matching = {
		e.name
		for e in frappe.get_all(
			"Employee",
			filters={**emp_filters, "name": ["in", list(emp_names)]},
			fields=["name"],
		)
	}
	return [r for r in rows if r.employee in matching][:50]