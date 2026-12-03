"""Attendance dashboard APIs."""

from __future__ import annotations

import frappe

from sapl.api.dashboard.common import (
	distinct_values,
	employee_location_field,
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
	loc_field = employee_location_field()
	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name as value", "employee_name as label"],
		order_by="employee_name asc",
		limit_page_length=1000,
	)
	# Keep label searchable even when names collide.
	for row in employees:
		if not row.label:
			row.label = row.value
		elif row.label != row.value:
			row.label = f"{row.label} ({row.value})"

	return {
		"departments": frappe.get_all(
			"Department", pluck="name", order_by="name", limit_page_length=200
		),
		"locations": (
			[
				r[0]
				for r in frappe.db.sql(
					f"""
					SELECT DISTINCT `{loc_field}` FROM `tabEmployee`
					WHERE IFNULL(`{loc_field}`, '') != ''
					ORDER BY `{loc_field}`
					"""
				)
			]
			if loc_field
			else []
		),
		"employees": employees,
		"years": year_options(("Attendance", "attendance_date"), ("Timesheet", "start_date")),
		"months": month_options(),
		"statuses": ["Present", "Absent", "Half Day", "On Leave", "Work From Home"],
		"shift_types": frappe.get_all("Shift Type", pluck="name", order_by="name")
		if frappe.db.exists("DocType", "Shift Type")
		else [],
		"activity_types": distinct_values("Timesheet Detail", "activity_type"),
	}


def _resolve_employee_ids(filters: dict) -> list[str] | None:
	"""Return employee IDs for location/employee filters, or None when unfiltered."""
	ids = None
	loc_field = employee_location_field()
	if filters.get("location") and loc_field:
		ids = set(
			frappe.get_all("Employee", filters={loc_field: filters["location"]}, pluck="name")
		)

	employee = (filters.get("employee") or filters.get("employee_name") or "").strip()
	if employee:
		matched = set()
		if frappe.db.exists("Employee", employee):
			matched.add(employee)
		else:
			matched.update(
				frappe.get_all(
					"Employee",
					filters={"employee_name": ["like", f"%{employee}%"]},
					pluck="name",
				)
			)
		ids = matched if ids is None else ids.intersection(matched)

	if ids is None:
		return None
	return list(ids)


def _employee_ids_for_department(filters: dict, employee_ids: list | None) -> list | None:
	"""Narrow employee IDs by Department for doctypes without a department column."""
	if not filters.get("department"):
		return employee_ids
	dept = set(frappe.get_all("Employee", filters={"department": filters["department"]}, pluck="name"))
	return list(dept if employee_ids is None else dept.intersection(employee_ids))


def _attendance_filters(filters: dict) -> dict:
	"""Attendance filters: Year / Month (default this month), Department,
	Employee / Location and Status."""
	start, end = period_bounds(filters, month_bounds())
	att_filters = {"attendance_date": ["between", [str(start), str(end)]], "docstatus": 1}
	if filters.get("department") and frappe.db.has_column("Attendance", "department"):
		att_filters["department"] = filters["department"]
	if filters.get("status"):
		att_filters["status"] = filters["status"]
	employee_ids = _resolve_employee_ids(filters)
	if employee_ids is not None:
		att_filters["employee"] = ["in", employee_ids or ["__none__"]]
	return att_filters


def _metrics(filters: dict) -> dict:
	att_filters = _attendance_filters(filters)

	def count(**extra):
		return frappe.db.count("Attendance", {**att_filters, **extra})

	return {
		"present": count(status="Present"),
		"absent": count(status="Absent"),
		"half_day": count(status="Half Day"),
		"on_leave": count(status="On Leave"),
		"late_entry": count(late_entry=1) if frappe.db.has_column("Attendance", "late_entry") else 0,
		"early_exit": count(early_exit=1) if frappe.db.has_column("Attendance", "early_exit") else 0,
	}


def _by_status(filters: dict) -> list[dict]:
	m = _metrics({k: v for k, v in filters.items() if k != "status"})
	return with_colors(
		[
			{"name": "Present", "value": m["present"]},
			{"name": "Absent", "value": m["absent"]},
			{"name": "Half Day", "value": m["half_day"]},
			{"name": "On Leave", "value": m["on_leave"]},
		]
	)


def _by_department(filters: dict) -> list[dict]:
	if not frappe.db.has_column("Attendance", "department"):
		return []
	rows = frappe.get_all(
		"Attendance",
		filters=_attendance_filters(filters),
		fields=["department", "count(name) as value"],
		group_by="department",
		order_by="value desc",
		limit_page_length=15,
	)
	return with_colors([{"name": r.department or "Not Set", "value": r.value} for r in rows])


def _attendance_count(filters: dict) -> list[dict]:
	"""Attendance per day in the selected month (this month by default)."""
	rows = frappe.get_all(
		"Attendance",
		filters=_attendance_filters(filters),
		fields=["attendance_date", "count(name) as value"],
		group_by="attendance_date",
		order_by="attendance_date asc",
	)
	return with_colors(
		[{"name": r.attendance_date.strftime("%d-%b"), "value": r.value} for r in rows]
	)


def _shift_breakup(filters: dict) -> list[dict]:
	"""Shift Assignments active in the period, by shift type."""
	if not frappe.db.exists("DocType", "Shift Assignment"):
		return []
	field = "shift_type" if frappe.db.has_column("Shift Assignment", "shift_type") else "shift"
	if not frappe.db.has_column("Shift Assignment", field):
		return []
	shift_filters = {"docstatus": 1}
	bounds = period_bounds(filters)
	if bounds:
		shift_filters["start_date"] = ["<=", str(bounds[1])]
	if filters.get("shift_type"):
		shift_filters[field] = filters["shift_type"]
	employee_ids = _employee_ids_for_department(filters, _resolve_employee_ids(filters))
	if employee_ids is not None:
		shift_filters["employee"] = ["in", employee_ids or ["__none__"]]
	rows = frappe.get_all(
		"Shift Assignment",
		filters=shift_filters,
		fields=[f"{field} as name", "count(name) as value"],
		group_by=field,
		order_by="value desc",
		limit_page_length=12,
	)
	return with_colors([{"name": r.name or "Not Set", "value": r.value} for r in rows])


def _timesheet_conditions(filters: dict) -> tuple[list[str], dict]:
	start, end = period_bounds(filters, month_bounds())
	conditions = ["t.docstatus < 2", "t.start_date BETWEEN %(start)s AND %(end)s"]
	values = {"start": str(start), "end": str(end)}
	if filters.get("department") and frappe.db.has_column("Timesheet", "department"):
		conditions.append("t.department = %(department)s")
		values["department"] = filters["department"]
	employee_ids = _resolve_employee_ids(filters)
	if employee_ids is not None and frappe.db.has_column("Timesheet", "employee"):
		conditions.append("t.employee IN %(employees)s")
		values["employees"] = tuple(employee_ids) or ("__none__",)
	return conditions, values


def _timesheet_activity(filters: dict) -> list[dict]:
	if not (
		frappe.db.exists("DocType", "Timesheet Detail")
		and frappe.db.has_column("Timesheet Detail", "activity_type")
	):
		return []
	conditions, values = _timesheet_conditions(filters)
	if filters.get("activity_type"):
		conditions.append("d.activity_type = %(activity_type)s")
		values["activity_type"] = filters["activity_type"]
	return with_colors(
		frappe.db.sql(
			f"""
			SELECT COALESCE(d.activity_type, 'Other') as name,
				COUNT(d.name) as value,
				ROUND(SUM(IFNULL(d.hours, 0)), 1) as hours
			FROM `tabTimesheet Detail` d
			INNER JOIN `tabTimesheet` t ON t.name = d.parent
			WHERE {" AND ".join(conditions)}
			GROUP BY d.activity_type
			ORDER BY value DESC
			LIMIT 12
			""",
			values,
			as_dict=True,
		)
	)


def _department_timesheet_hours(filters: dict) -> list[dict]:
	if not (
		frappe.db.has_column("Timesheet", "department")
		and frappe.db.has_column("Timesheet", "total_hours")
	):
		return []
	conditions, values = _timesheet_conditions(filters)
	return with_colors(
		frappe.db.sql(
			f"""
			SELECT COALESCE(t.department, 'Not Set') as name,
				ROUND(SUM(IFNULL(t.total_hours, 0)), 1) as value
			FROM `tabTimesheet` t
			WHERE {" AND ".join(conditions)}
			GROUP BY t.department
			ORDER BY value DESC
			LIMIT 15
			""",
			values,
			as_dict=True,
		)
	)


def _recent(filters: dict) -> list[dict]:
	return frappe.get_all(
		"Attendance",
		filters=_attendance_filters(filters),
		fields=["name", "employee", "employee_name", "attendance_date", "status", "department"],
		order_by="attendance_date desc",
		limit_page_length=25,
	)


# Each chart is built from the raw (parsed) filters so it can be fetched on
# its own with chart-specific filters via `get_chart`.
CHARTS = {
	"attendance_count": _attendance_count,
	"by_status": _by_status,
	"by_department": _by_department,
	"shift_breakup": _shift_breakup,
	"timesheet_activity": _timesheet_activity,
	"department_timesheet_hours": _department_timesheet_hours,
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
