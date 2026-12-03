"""Shared helpers for Sapl HR dashboards."""

from __future__ import annotations

import calendar

import frappe
from frappe.utils import add_months, get_first_day, get_last_day, getdate, today

LOCATIONS = ["Pune", "Mumbai", "Kolhapur", "Others"]
DEFAULT_INTERVIEW_ROUNDS = ["Screening", "HR Round"]


def parse_filters(filters=None) -> dict:
	if not filters:
		return {}
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	# Handle double-encoded JSON from some clients
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	return dict(filters or {})


def month_bounds(as_of=None):
	as_of = getdate(as_of or today())
	return get_first_day(as_of), get_last_day(as_of)


def year_bounds(as_of=None):
	as_of = getdate(as_of or today())
	return getdate(f"{as_of.year}-01-01"), getdate(f"{as_of.year}-12-31")


def quarter_bounds(as_of=None):
	as_of = getdate(as_of or today())
	q = (as_of.month - 1) // 3
	start_month = q * 3 + 1
	start = getdate(f"{as_of.year}-{start_month:02d}-01")
	end = get_last_day(add_months(start, 2))
	return start, end


def next_month_bounds(as_of=None):
	as_of = getdate(as_of or today())
	nxt = add_months(as_of, 1)
	return get_first_day(nxt), get_last_day(nxt)


def has_column(doctype: str, column: str) -> bool:
	return frappe.db.has_column(doctype, column)


def employee_location_field() -> str | None:
	"""Employee field used for Location-wise chart / Location filter.

	Prefer a filled work/office location field over an empty custom column.
	"""
	for field in (
		"custom_work_location",
		"custom_local_office_location",
		"custom_location",
		"branch",
	):
		if not has_column("Employee", field):
			continue
		filled = frappe.db.sql(
			f"""
			SELECT COUNT(*) FROM `tabEmployee`
			WHERE IFNULL(`{field}`, '') != ''
			"""
		)[0][0]
		if filled:
			return field
	return None


def applicant_gender_field() -> str | None:
	if has_column("Job Applicant", "custom_gender"):
		return "custom_gender"
	if has_column("Job Applicant", "gender"):
		return "gender"
	return None


def applicant_location_field() -> str | None:
	if has_column("Job Applicant", "custom_location"):
		return "custom_location"
	return None


def _best_filled_field(doctype: str, candidates: list[str]) -> str | None:
	"""Return the candidate column that has the most non-empty values."""
	best_field = None
	best_count = -1
	for field in candidates:
		if not has_column(doctype, field):
			continue
		count = frappe.db.sql(
			f"""
			SELECT COUNT(*) FROM `tab{doctype}`
			WHERE IFNULL(`{field}`, '') != ''
			"""
		)[0][0]
		if count > best_count:
			best_count = count
			best_field = field
	return best_field


def applicant_agency_field() -> str | None:
	"""Job Applicant field used for Agency Performance / Agency Name filter."""
	# Agency Name (Link -> Agency) is the source of truth once it exists
	if has_column("Job Applicant", "custom_agency_name_"):
		return "custom_agency_name_"

	return _best_filled_field(
		"Job Applicant",
		[
			"custom_agency_name_",  # Link -> Agency
			"custom_preferance_person_agency_name_",  # Preference Person / Agency Name
			"custom_agency_name",
			"source",
		],
	)


def applicant_job_field() -> str | None:
	"""Job Applicant field used for Job Opening filter / By Job Opening chart."""
	return _best_filled_field(
		"Job Applicant",
		[
			"job_title",  # standard Link -> Job Opening
			"custom_job__title",  # free-text job title used on this site
			"designation",
		],
	)


def count_by(doctype: str, field: str, filters: dict | None = None, *, key=None, order="value desc",
		limit: int | None = None) -> list[dict]:
	"""Rows per value of `field` as [{"name": value, "value": count}].

	Counted in Python: Frappe v16 rejects SQL functions as strings in get_all fields
	("count(name) as value") and v15 does not accept the dict syntax that replaces them.
	get_all keeps the user's permissions. `key` maps the raw value (e.g. a date to its year).
	"""
	from collections import Counter, defaultdict

	# Group like MariaDB's GROUP BY does: case-insensitive, trailing spaces ignored
	counts, spellings = Counter(), defaultdict(Counter)
	for v in frappe.get_all(doctype, filters=filters or {}, pluck=field):
		v = key(v) if key and v is not None else v
		group = v.rstrip().casefold() if isinstance(v, str) else v
		counts[group] += 1
		spellings[group][v] += 1
	rows = [frappe._dict(name=spellings[g].most_common(1)[0][0], value=n) for g, n in counts.items()]
	if order == "value desc":
		rows.sort(key=lambda r: r.value, reverse=True)
	else:
		rows.sort(key=lambda r: (r.name is None, str(r.name)))
	return rows[:limit] if limit else rows


def group_count(doctype: str, field: str, filters: dict | None = None) -> list[dict]:
	filters = dict(filters or {})
	if not field or not has_column(doctype, field):
		return []
	# Keep an existing filter on this field (e.g. Agency Name = Naukri.com).
	# Only require the field to be set when it is not already filtered.
	if field not in filters:
		filters[field] = ["is", "set"]
	return [{"name": r.name or "Not Set", "value": r.value} for r in count_by(doctype, field, filters)]


def metric_colors():
	return ["#10b981", "#f59e0b", "#6366f1", "#ec4899", "#8b5cf6", "#14b8a6", "#0ea5e9", "#ef4444"]


def with_colors(rows: list[dict]) -> list[dict]:
	colors = metric_colors()
	out = []
	for i, row in enumerate(rows):
		item = dict(row)
		item["color"] = colors[i % len(colors)]
		out.append(item)
	return out


def employee_base_filters(filters: dict) -> dict:
	out = {"status": filters.get("employee_status") or filters.get("status") or "Active"}
	loc_field = employee_location_field()
	if filters.get("location") and loc_field:
		out[loc_field] = filters["location"]
	if filters.get("gender"):
		out["gender"] = filters["gender"]
	if filters.get("department"):
		out["department"] = filters["department"]
	if filters.get("designation"):
		out["designation"] = filters["designation"]
	if filters.get("employment_type") and has_column("Employee", "employment_type"):
		out["employment_type"] = filters["employment_type"]
	return out


# ---- per-chart filters -----------------------------------------------------


def period_bounds(filters: dict, default=None) -> tuple | None:
	"""(start, end) dates for the Year / Month chart filters.

	Year only -> that year; Month only -> that month of the current year;
	neither -> `default` (e.g. month_bounds()) or None for "all time".
	"""
	year, month = filters.get("year"), filters.get("month")
	if not year and not month:
		return default
	year = int(year or getdate(today()).year)
	if month:
		start = getdate(f"{year}-{int(month):02d}-01")
		return start, get_last_day(start)
	return getdate(f"{year}-01-01"), getdate(f"{year}-12-31")


def between(bounds: tuple, datetime_field: bool = False) -> list:
	"""Frappe `between` filter value; covers the whole last day for datetimes."""
	start, end = bounds
	return ["between", [str(start), f"{end} 23:59:59.999999" if datetime_field else str(end)]]


def month_options() -> list[dict]:
	return [{"label": calendar.month_name[i], "value": str(i)} for i in range(1, 13)]


def year_options(*sources: tuple[str, str]) -> list[str]:
	"""Distinct years found in (doctype, date_field) pairs, newest first."""
	years = set()
	for doctype, field in sources:
		if frappe.db.exists("DocType", doctype) and has_column(doctype, field):
			years.update(
				r[0]
				for r in frappe.db.sql(f"SELECT DISTINCT YEAR(`{field}`) FROM `tab{doctype}`")
				if r[0]
			)
	years.add(getdate(today()).year)
	return [str(y) for y in sorted(years, reverse=True)]


def distinct_values(doctype: str, field: str) -> list:
	if not frappe.db.exists("DocType", doctype) or not has_column(doctype, field):
		return []
	return [
		v
		for v in frappe.get_all(doctype, pluck=field, distinct=True, order_by=f"{field} asc")
		if v
	]


def run_chart(charts: dict, chart: str, filters) -> list | dict:
	"""Shared body of each dashboard's `get_chart` endpoint."""
	if chart not in charts:
		frappe.throw(f"Unknown chart: {chart}")
	return charts[chart](parse_filters(filters))
