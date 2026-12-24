"""Recruitment dashboard APIs."""

from __future__ import annotations

import calendar
import re

import frappe
from frappe.utils import get_last_day, getdate, today

from sapl.utils.compat import interview_round_doctype, interview_round_field, interview_round_name_field

from sapl.api.dashboard.common import (
	LOCATIONS,
	applicant_agency_field,
	applicant_gender_field,
	applicant_job_field,
	applicant_location_field,
	group_count,
	month_bounds,
	parse_filters,
	with_colors,
)
from sapl.api.interview import POSITION_FIELD, get_position_options, position_values


def _distinct_values(field: str) -> list:
	if not field:
		return []
	return [
		r[0]
		for r in frappe.db.sql(
			f"""
			SELECT DISTINCT `{field}`
			FROM `tabJob Applicant`
			WHERE IFNULL(`{field}`, '') != ''
			ORDER BY `{field}`
			"""
		)
	]


def _as_list(value) -> list:
	if value is None or value == "":
		return []
	if isinstance(value, (list, tuple)):
		return [v for v in value if v not in (None, "")]
	if isinstance(value, str):
		# JSON array from some clients
		if value.startswith("["):
			try:
				parsed = frappe.parse_json(value)
				if isinstance(parsed, list):
					return [v for v in parsed if v not in (None, "")]
			except Exception:
				pass
		return [value]
	return [value]


def _period_range(filters: dict) -> list[str] | None:
	"""Creation range for the Year / Month filters.

	Month without a year falls back to the current year.
	"""
	year = filters.get("year")
	month = filters.get("month")
	if not year and not month:
		return None
	year = int(year or getdate(today()).year)
	if month:
		start = getdate(f"{year}-{int(month):02d}-01")
		end = get_last_day(start)
	else:
		start = getdate(f"{year}-01-01")
		end = getdate(f"{year}-12-31")
	return [f"{start} 00:00:00", f"{end} 23:59:59.999999"]


def _manager_job_values(manager: str) -> list[str]:
	"""Job Opening names + titles whose Job Requisition was raised by `manager`.

	Applicants store either the opening name or its title in the job field,
	so both are returned for matching.
	"""
	if not frappe.db.exists("DocType", "Job Requisition"):
		return []
	rows = frappe.db.sql(
		"""
		SELECT jo.name, jo.job_title
		FROM `tabJob Opening` jo
		INNER JOIN `tabJob Requisition` jr ON jr.name = jo.job_requisition
		WHERE jr.requested_by = %(m)s OR jr.requested_by_name = %(m)s
		""",
		{"m": manager},
		as_dict=True,
	)
	values = set()
	for r in rows:
		values.update(v for v in (r.name, r.job_title) if v)
	return sorted(values)


def _location_job_values(location: str) -> list[str]:
	"""Job values (opening names / titles) for a location.

	Matches Job Openings whose location mentions it, plus applicant job titles
	that carry the city in the title (e.g. "Executive Operations Support Mumbai").
	"""
	like = f"%{location}%"
	values = set()
	for r in frappe.db.sql(
		"SELECT name, job_title FROM `tabJob Opening` WHERE location LIKE %s", (like,), as_dict=True
	):
		values.update(v for v in (r.name, r.job_title) if v)
	job_field = applicant_job_field()
	if job_field:
		values.update(
			r[0]
			for r in frappe.db.sql(
				f"SELECT DISTINCT `{job_field}` FROM `tabJob Applicant` WHERE `{job_field}` LIKE %s",
				(like,),
			)
		)
	return sorted(values)


def _applicant_location_filled() -> bool:
	field = applicant_location_field()
	return bool(
		field
		and frappe.db.sql(
			f"SELECT 1 FROM `tabJob Applicant` WHERE IFNULL(`{field}`, '') != '' LIMIT 1"
		)
	)


def _applicant_filters(filters: dict) -> dict:
	out = {}
	gender_field = applicant_gender_field()
	location_field = applicant_location_field()
	agency_field = applicant_agency_field()
	job_field = applicant_job_field()

	if filters.get("gender") and gender_field:
		out[gender_field] = filters["gender"]

	# Job Opening, Manager and (when applicants carry no location) Location all
	# narrow the applicant's job field, so intersect them.
	jobs = None
	if filters.get("job_opening"):
		jobs = {filters["job_opening"]}
	if filters.get("location"):
		if _applicant_location_filled():
			out[location_field] = filters["location"]
		else:
			found = set(_location_job_values(filters["location"]))
			jobs = found if jobs is None else jobs & found
	if filters.get("manager"):
		found = set(_manager_job_values(filters["manager"]))
		jobs = found if jobs is None else jobs & found
	if jobs is not None and job_field:
		# Sentinel keeps the filter restrictive when nothing matches
		out[job_field] = ["in", sorted(jobs) or ["__no_job__"]]
	agencies = _as_list(filters.get("agency_name"))
	if agencies and agency_field:
		out[agency_field] = agencies[0] if len(agencies) == 1 else ["in", agencies]
	if filters.get("status"):
		out["status"] = filters["status"]

	period = _period_range(filters)
	if period:
		out["creation"] = ["between", period]
	return out


def _sql_conditions(field_filters: dict, alias: str = "") -> tuple[list[str], list]:
	"""Translate simple frappe-style filters (=, in, between) into SQL."""
	prefix = f"{alias}." if alias else ""
	conditions, values = [], []
	for key, value in field_filters.items():
		col = f"{prefix}`{key}`"
		if isinstance(value, (list, tuple)) and len(value) == 2:
			op, arg = value[0], value[1]
			if op == "in":
				vals = list(arg or [])
				if not vals:
					continue
				conditions.append(f"{col} IN ({', '.join(['%s'] * len(vals))})")
				values.extend(vals)
			elif op == "between":
				conditions.append(f"{col} BETWEEN %s AND %s")
				values.extend(arg)
			continue
		if isinstance(value, list):
			continue
		conditions.append(f"{col} = %s")
		values.append(value)
	return conditions, values


@frappe.whitelist()
def get_filter_options():
	gender_field = applicant_gender_field()
	location_field = applicant_location_field()
	agency_field = applicant_agency_field()
	job_field = applicant_job_field()

	genders = _distinct_values(gender_field) or frappe.get_all(
		"Gender", pluck="name", order_by="name"
	) or ["Male", "Female", "Others"]

	if _applicant_location_filled():
		locations = _distinct_values(location_field)
	else:
		locations = _split_locations(
			frappe.get_all("Job Opening", pluck="location", distinct=True)
			+ (
				frappe.get_all("Job Offer", pluck="custom_location", distinct=True)
				if frappe.db.has_column("Job Offer", "custom_location")
				else []
			)
		) or list(LOCATIONS)

	agencies = []
	if agency_field == "source":
		agencies = frappe.get_all("Job Applicant Source", pluck="name", order_by="name")
	elif agency_field == "custom_agency_name_":
		agencies = frappe.get_all("Agency", pluck="name", order_by="agency_name")
	elif agency_field:
		agencies = _distinct_values(agency_field)

	# Prefer values actually stored on applicants (custom_job__title etc.)
	job_values = _distinct_values(job_field)
	if job_values:
		job_openings = [{"name": v, "job_title": v, "status": None} for v in job_values]
	else:
		job_openings = frappe.get_all(
			"Job Opening",
			fields=["name", "job_title", "status"],
			order_by="modified desc",
			limit_page_length=200,
		)

	# All options of the Status dropdown (incl. ones not used yet), plus any legacy values in data
	options = (frappe.get_meta("Job Applicant").get_field("status").options or "").split("\n")
	statuses = list(dict.fromkeys([o for o in options if o] + _distinct_values("status"))) or [
		"Open",
		"Replied",
		"Rejected",
		"Hold",
		"Accepted",
	]

	years = sorted(
		{
			str(r[0])
			for r in frappe.db.sql(
				"""
				SELECT YEAR(creation) FROM `tabJob Applicant`
				UNION SELECT YEAR(scheduled_on) FROM `tabInterview`
				UNION SELECT YEAR(posted_on) FROM `tabJob Opening`
				"""
			)
			if r[0]
		},
		reverse=True,
	)
	months = [{"label": calendar.month_name[i], "value": str(i)} for i in range(1, 13)]

	managers = []
	if frappe.db.exists("DocType", "Job Requisition"):
		managers = frappe.db.sql(
			"""
			SELECT DISTINCT jr.requested_by AS value, jr.requested_by_name AS label
			FROM `tabJob Requisition` jr
			INNER JOIN `tabJob Opening` jo ON jo.job_requisition = jr.name
			WHERE IFNULL(jr.requested_by, '') != ''
			ORDER BY jr.requested_by_name
			""",
			as_dict=True,
		)

	return {
		"genders": genders,
		"locations": locations,
		"agencies": agencies,
		"job_openings": job_openings,
		"statuses": statuses,
		"years": years,
		"months": months,
		"managers": managers,
		"interview_rounds": frappe.get_all(interview_round_doctype(), pluck="name", order_by="creation"),
		"interview_statuses": list(
			dict.fromkeys(
				[o for o in (frappe.get_meta("Interview").get_field("status").options or "").split("\n") if o]
				+ _distinct("Interview", "status")
			)
		),
		"interviewers": frappe.db.sql(
			"""
			SELECT DISTINCT d.interviewer AS value, IFNULL(u.full_name, d.interviewer) AS label
			FROM `tabInterview Detail` d
			LEFT JOIN `tabUser` u ON u.name = d.interviewer
			WHERE d.parenttype = 'Interview' AND IFNULL(d.interviewer, '') != ''
			ORDER BY label
			""",
			as_dict=True,
		),
		"offer_designations": _distinct("Job Offer", "designation"),
		"departments": _distinct("Job Opening", "department"),
		"opening_statuses": _distinct("Job Opening", "status") or ["Open", "Closed"],
		"positions": [{"label": o["label"], "value": o["value"]} for o in get_position_options()],
	}


def _distinct(doctype: str, field: str) -> list:
	if not frappe.db.exists("DocType", doctype) or not frappe.db.has_column(doctype, field):
		return []
	return [
		v
		for v in frappe.get_all(doctype, pluck=field, distinct=True, order_by=f"{field} asc")
		if v
	]


def _split_locations(values: list) -> list[str]:
	"""Split combined locations ("Pune, Mumbai , And Kolhapur", "Mumbai/ Pune") into cities."""
	out = {}
	for value in values:
		for part in re.split(r"[/,&]|\band\b", value or "", flags=re.IGNORECASE):
			part = part.strip()
			if part:
				out.setdefault(part.lower(), part.title())
	return sorted(out.values())


def _group(field: str | None, ja_filters: dict) -> list[dict]:
	return with_colors(group_count("Job Applicant", field, ja_filters)) if field else []


def _without_period(ja_filters: dict) -> dict:
	return {k: v for k, v in ja_filters.items() if k != "creation"}


def _applicant_join(filters: dict, skip: tuple = ()) -> tuple[str, list[str], list]:
	"""JOIN + conditions restricting a doctype aliased `d` to matching applicants."""
	ja_filters = _without_period(
		_applicant_filters({k: v for k, v in filters.items() if k not in skip})
	)
	conditions, values = _sql_conditions(ja_filters, "ja")
	if not conditions:
		return "", [], []
	return "INNER JOIN `tabJob Applicant` ja ON ja.name = d.job_applicant", conditions, values


def _date_range(filters: dict) -> list[str] | None:
	period = _period_range(filters)
	return [period[0][:10], period[1][:10]] if period else None


def _interview_where(filters: dict) -> tuple[str, list[str], list]:
	"""Interview filters: Year / Month on scheduled date, stage (round),
	position, interviewer, plus applicant-level filters (manager, ...)."""
	join, ja_conditions, values = _applicant_join(filters)
	conditions = ["d.docstatus < 2", *ja_conditions]
	period = _date_range(filters)
	if period:
		conditions.append("d.scheduled_on BETWEEN %s AND %s")
		values.extend(period)
	if filters.get("interview_round"):
		conditions.append(f"d.`{interview_round_field()}` = %s")
		values.append(filters["interview_round"])
	if filters.get("position") and frappe.db.has_column("Interview", POSITION_FIELD):
		positions = position_values(filters["position"]) or ["__no_position__"]
		conditions.append(f"d.`{POSITION_FIELD}` IN ({', '.join(['%s'] * len(positions))})")
		values.extend(positions)
	if filters.get("interviewer"):
		conditions.append(
			"""EXISTS (
				SELECT 1 FROM `tabInterview Detail` idt
				WHERE idt.parent = d.name AND idt.parenttype = 'Interview' AND idt.interviewer = %s
			)"""
		)
		values.append(filters["interviewer"])
	return join, conditions, values


def _interview_status(filters: dict) -> list[dict]:
	if not frappe.db.exists("DocType", "Interview"):
		return []
	join, conditions, values = _interview_where(filters)
	rows = frappe.db.sql(
		f"""
		SELECT d.status AS name, COUNT(d.name) AS value
		FROM `tabInterview` d
		{join}
		WHERE {" AND ".join(conditions)} AND IFNULL(d.status, '') != ''
		GROUP BY d.status
		ORDER BY value DESC
		""",
		tuple(values),
		as_dict=True,
	)
	return with_colors(rows)


def _offer_status(filters: dict) -> list[dict]:
	"""Job Offers by status. Year / Month use the offer date; Location /
	Designation come from the offer itself."""
	if not frappe.db.exists("DocType", "Job Offer") or not frappe.db.has_column("Job Offer", "status"):
		return []
	join, ja_conditions, values = _applicant_join(filters, skip=("location",))
	conditions = ["d.docstatus < 2", "IFNULL(d.status, '') != ''", *ja_conditions]
	period = _date_range(filters)
	if period:
		conditions.append("d.offer_date BETWEEN %s AND %s")
		values.extend(period)
	if filters.get("location") and frappe.db.has_column("Job Offer", "custom_location"):
		conditions.append("d.custom_location LIKE %s")
		values.append(f"%{filters['location']}%")
	if filters.get("designation"):
		conditions.append("d.designation = %s")
		values.append(filters["designation"])

	rows = frappe.db.sql(
		f"""
		SELECT d.status AS name, COUNT(d.name) AS value
		FROM `tabJob Offer` d
		{join}
		WHERE {" AND ".join(conditions)}
		GROUP BY d.status
		ORDER BY value DESC
		""",
		tuple(values),
		as_dict=True,
	)
	return with_colors(rows)


def _interview_stages(filters: dict) -> list[dict]:
	"""Applicants by their current stage = round of their latest interview.

	Interview Status filters on that latest interview (e.g. "Pending" at
	Technical Test 1); Year / Month / Interviewer narrow the interviews considered.
	"""
	name_field = interview_round_name_field()
	rounds = frappe.get_all(interview_round_doctype(), fields=["name", name_field], order_by="creation")
	labels = {r.name: r.get(name_field) or r.name for r in rounds}
	stage_names = list(labels.values())
	for required in ("Screening", "HR Round"):
		if required not in stage_names:
			stage_names.insert(0 if required == "Screening" else min(1, len(stage_names)), required)
	counts = {s: 0 for s in stage_names}

	rows = []
	if frappe.db.exists("DocType", "Interview"):
		join, conditions, values = _interview_where(filters)
		outer, outer_values = "", []
		if filters.get("interview_status"):
			outer = "AND t.status = %s"
			outer_values.append(filters["interview_status"])
		rows = frappe.db.sql(
			f"""
			SELECT t.stage, COUNT(*) AS value
			FROM (
				SELECT d.`{interview_round_field()}` AS stage, d.status,
					ROW_NUMBER() OVER (
						PARTITION BY d.job_applicant ORDER BY d.scheduled_on DESC, d.creation DESC
					) AS rn
				FROM `tabInterview` d
				{join}
				WHERE {" AND ".join(conditions)} AND IFNULL(d.job_applicant, '') != ''
			) t
			WHERE t.rn = 1 {outer}
			GROUP BY t.stage
			""",
			tuple(values + outer_values),
			as_dict=True,
		)

	for r in rows:
		if not r.stage:
			continue
		stage = labels.get(r.stage, r.stage)
		counts[stage] = counts.get(stage, 0) + r.value
		if stage not in stage_names:
			stage_names.append(stage)

	return with_colors([{"name": s, "value": counts.get(s, 0)} for s in stage_names])


def _application_frequency(filters: dict) -> list[dict]:
	"""Applications per month: last 6 months, or the selected Year / Month."""
	ja_filters = _applicant_filters(filters)
	conditions, values = _sql_conditions(ja_filters)
	if "creation" not in ja_filters:
		conditions.insert(0, "creation >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)")
	rows = frappe.db.sql(
		f"""
		SELECT DATE_FORMAT(creation, '%%Y-%%m') as name, COUNT(name) as value
		FROM `tabJob Applicant`
		WHERE {" AND ".join(conditions)}
		GROUP BY DATE_FORMAT(creation, '%%Y-%%m')
		ORDER BY name
		""",
		tuple(values),
		as_dict=True,
	)
	return with_colors(rows)


def _openings_by(field: str, filters: dict) -> list[dict]:
	"""Job Openings (Open by default) grouped by `field`.

	Year / Month use the posted date; Location matches the opening's location.
	"""
	if not frappe.db.exists("DocType", "Job Opening") or not frappe.db.has_column("Job Opening", field):
		return []
	jo_filters = {"status": filters.get("opening_status") or "Open"}
	period = _date_range(filters)
	if period:
		jo_filters["posted_on"] = ["between", [period[0], f"{period[1]} 23:59:59.999999"]]
	if filters.get("location"):
		jo_filters["location"] = ["like", f"%{filters['location']}%"]
	if filters.get("department"):
		jo_filters["department"] = filters["department"]
	if filters.get("manager"):
		jo_filters["name"] = ["in", _manager_job_values(filters["manager"]) or ["__no_job__"]]
	return with_colors(group_count("Job Opening", field, jo_filters))


def _recent_applicants(filters: dict) -> list[dict]:
	ja_filters = _applicant_filters(filters)
	gender_field = applicant_gender_field()
	location_field = applicant_location_field()
	agency_field = applicant_agency_field()
	job_field = applicant_job_field()

	fields = ["name", "applicant_name", "status", "creation"]
	if job_field and job_field not in fields:
		fields.append(job_field)
	if "job_title" not in fields and frappe.db.has_column("Job Applicant", "job_title"):
		fields.append("job_title")
	if frappe.db.has_column("Job Applicant", "current_interview_round"):
		fields.append("current_interview_round")
	if agency_field and agency_field not in fields:
		fields.append(agency_field)
	if gender_field and gender_field not in fields:
		fields.append(gender_field)
	if location_field and location_field not in fields:
		fields.append(location_field)

	rows = frappe.get_all(
		"Job Applicant",
		filters=ja_filters,
		fields=fields,
		order_by="creation desc",
		limit_page_length=25,
	)
	for row in rows:
		row["gender"] = row.get(gender_field) if gender_field else None
		row["location"] = row.get(location_field) if location_field else None
		row["agency"] = row.get(agency_field) if agency_field else None
		if job_field:
			row["job_title"] = row.get(job_field) or row.get("job_title")
	return rows


# Each chart is built from the raw (parsed) filters so it can be fetched on
# its own with chart-specific filters via `get_chart`.
CHARTS = {
	"agency_performance": lambda f: _group(applicant_agency_field(), _applicant_filters(f)),
	"interview_stages": _interview_stages,
	"pipeline": lambda f: _group("status", _applicant_filters(f)),
	"interview_status": _interview_status,
	"offer_status": _offer_status,
	"by_gender": lambda f: _group(applicant_gender_field(), _applicant_filters(f)),
	"by_location": lambda f: _group(applicant_location_field(), _applicant_filters(f)),
	"by_country": lambda f: _group(
		"country" if frappe.db.has_column("Job Applicant", "country") else None,
		_applicant_filters(f),
	),
	"by_job_opening": lambda f: _group(applicant_job_field(), _applicant_filters(f)),
	"application_frequency": _application_frequency,
	"department_openings": lambda f: _openings_by("department", f),
	"designation_openings": lambda f: _openings_by("designation", f),
	"recent_applicants": _recent_applicants,
}


@frappe.whitelist()
def get_chart(chart: str, filters=None):
	if chart not in CHARTS:
		frappe.throw(f"Unknown chart: {chart}")
	return CHARTS[chart](parse_filters(filters))


@frappe.whitelist()
def get_dashboard(filters=None):
	filters = parse_filters(filters)
	ja_filters = _applicant_filters(filters)
	start, end = month_bounds()

	month_filters = dict(ja_filters)
	month_filters["creation"] = ["between", [str(start), f"{end} 23:59:59.999999"]]

	openings = frappe.db.count("Job Opening", {"status": "Open"})
	applicants_month = frappe.db.count("Job Applicant", month_filters)
	accepted = frappe.db.count("Job Applicant", {**ja_filters, "status": "Accepted"})
	rejected = frappe.db.count("Job Applicant", {**ja_filters, "status": "Rejected"})
	open_applicants = frappe.db.count("Job Applicant", {**ja_filters, "status": "Open"})

	offers_month = 0
	accepted_offers = 0
	if frappe.db.exists("DocType", "Job Offer"):
		offer_period = {"creation": ["between", [str(start), f"{end} 23:59:59.999999"]]}
		offers_month = frappe.db.count("Job Offer", offer_period)
		if frappe.db.has_column("Job Offer", "status"):
			accepted_offers = frappe.db.count("Job Offer", {**offer_period, "status": "Accepted"})

	total_applicants = frappe.db.count("Job Applicant", ja_filters) or 0
	applicant_to_hire_pct = (
		round((accepted / total_applicants) * 100, 1) if total_applicants else 0
	)
	offer_acceptance_rate = (
		round((accepted_offers / offers_month) * 100, 1) if offers_month else 0
	)

	return {
		"metrics": {
			"job_openings": openings,
			"applicants_this_month": applicants_month,
			"accepted": accepted,
			"rejected": rejected,
			"open_applicants": open_applicants,
			"job_offers_this_month": offers_month,
			"applicant_to_hire_pct": applicant_to_hire_pct,
			"offer_acceptance_rate": offer_acceptance_rate,
		},
		**{key: build(filters) for key, build in CHARTS.items()},
	}
