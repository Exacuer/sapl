"""Employee Lifecycle dashboard APIs."""

from __future__ import annotations

import frappe

from sapl.api.dashboard.common import (
	between,
	distinct_values,
	has_column,
	month_options,
	parse_filters,
	period_bounds,
	run_chart,
	with_colors,
	year_bounds,
	year_options,
)

# Date each lifecycle record is filtered on for the Year / Month chart filters
DATE_FIELDS = {
	"Employee Onboarding": "date_of_joining",
	"Employee Separation": "resignation_letter_date",
	"Employee Promotion": "promotion_date",
	"Employee Transfer": "transfer_date",
	"Employee Grievance": "date",
	"Training Event": "start_time",
}


def _existing_fields(doctype: str, fields: list[str]) -> list[str]:
	out = ["name"]
	for field in fields:
		if field == "name":
			continue
		if has_column(doctype, field):
			out.append(field)
	return out


def _count_in_month(doctype: str, date_field: str | None, start, end, company=None) -> int:
	if not frappe.db.exists("DocType", doctype):
		return 0
	filters = {}
	if date_field and has_column(doctype, date_field):
		filters[date_field] = ["between", [str(start), str(end)]]
	elif has_column(doctype, "creation"):
		filters["creation"] = ["between", [str(start), str(end)]]
	else:
		return 0
	if company and has_column(doctype, "company"):
		filters["company"] = company
	return frappe.db.count(doctype, filters)


def _record_filters(doctype: str, filters: dict) -> dict:
	"""Company, Year / Month on the record's own date, Department, Designation
	and Status (boarding / grievance / event status) where the doctype has them."""
	out = {}
	if filters.get("company") and has_column(doctype, "company"):
		out["company"] = filters["company"]
	date_field = DATE_FIELDS.get(doctype)
	bounds = period_bounds(filters)
	if bounds and date_field and has_column(doctype, date_field):
		out[date_field] = between(bounds, datetime_field=date_field == "start_time")
	for key in ("department", "designation"):
		if filters.get(key) and has_column(doctype, key):
			out[key] = filters[key]
	if filters.get("status"):
		for field in ("boarding_status", "event_status", "status"):
			if has_column(doctype, field):
				out[field] = filters["status"]
				break
	return out


def _recent(doctype: str, fields: list[str], filters: dict, limit=15) -> list[dict]:
	if not frappe.db.exists("DocType", doctype):
		return []
	return frappe.get_all(
		doctype,
		filters=_record_filters(doctype, filters),
		fields=_existing_fields(doctype, fields),
		order_by="modified desc",
		limit_page_length=limit,
	)


def _grouped(doctype: str, field: str, filters: dict, limit=12) -> list[dict]:
	if not frappe.db.exists("DocType", doctype) or not has_column(doctype, field):
		return []
	rows = frappe.get_all(
		doctype,
		filters=_record_filters(doctype, filters),
		fields=[field, "count(name) as value"],
		group_by=field,
		order_by="value desc",
		limit_page_length=limit,
	)
	return with_colors([{"name": r.get(field) or "Other", "value": r.value} for r in rows])


def _year_on_year(doctype: str, filters: dict) -> list[dict]:
	date_field = DATE_FIELDS[doctype]
	if not frappe.db.exists("DocType", doctype) or not has_column(doctype, date_field):
		return []
	rows = frappe.get_all(
		doctype,
		filters={**_record_filters(doctype, filters), date_field: ["is", "set"]},
		fields=[f"YEAR({date_field}) as name", "count(name) as value"],
		group_by=f"YEAR({date_field})",
		order_by="name asc",
	)
	return with_colors([{"name": str(r.name), "value": r.value} for r in rows])


def _promotion_from_to(promotions: list[dict]) -> list[dict]:
	"""Fill From/To designation from Employee Property History when present."""
	if not promotions or not frappe.db.exists("DocType", "Employee Property History"):
		return promotions
	names = [p.name for p in promotions]
	rows = frappe.get_all(
		"Employee Property History",
		filters={"parent": ["in", names], "parenttype": "Employee Promotion"},
		fields=["parent", "property", "fieldname", "current", "new"],
		order_by="idx asc",
	)
	by_parent: dict[str, list] = {}
	for row in rows:
		by_parent.setdefault(row.parent, []).append(row)

	for promo in promotions:
		children = by_parent.get(promo.name) or []
		designation_row = next(
			(
				c
				for c in children
				if (c.fieldname or "").lower() == "designation"
				or (c.property or "").lower() == "designation"
			),
			children[0] if children else None,
		)
		if designation_row:
			promo["current_designation"] = designation_row.current
			promo["new_designation"] = designation_row.new
		else:
			promo.setdefault("current_designation", promo.get("department") or "—")
			promo.setdefault("new_designation", "—")
	return promotions


def _training_group_field() -> str | None:
	if not frappe.db.exists("DocType", "Training Event"):
		return None
	if has_column("Training Event", "training_program") and frappe.db.count(
		"Training Event", {"training_program": ["is", "set"]}
	):
		return "training_program"
	for field in ("type", "event_name"):
		if has_column("Training Event", field):
			return field
	return None


def _promotions(filters: dict) -> list[dict]:
	return _promotion_from_to(
		_recent(
			"Employee Promotion",
			["employee", "employee_name", "promotion_date", "department", "current_ctc", "revised_ctc"],
			filters,
		)
	)


# Each chart is built from the raw (parsed) filters so it can be fetched on
# its own with chart-specific filters via `get_chart`.
CHARTS = {
	"grievance_type": lambda f: _grouped("Employee Grievance", "grievance_type", f),
	"training_type": lambda f: _grouped("Training Event", _training_group_field(), f)
	if _training_group_field()
	else [],
	"yoy_promotions": lambda f: _year_on_year("Employee Promotion", f),
	"yoy_transfers": lambda f: _year_on_year("Employee Transfer", f),
	"onboardings": lambda f: _recent(
		"Employee Onboarding",
		["employee", "employee_name", "date_of_joining", "boarding_status", "department", "designation"],
		f,
	),
	"separations": lambda f: _recent(
		"Employee Separation",
		["employee", "employee_name", "resignation_letter_date", "boarding_status", "department", "designation"],
		f,
	),
	"promotions": _promotions,
	"transfers": lambda f: _recent(
		"Employee Transfer",
		["employee", "employee_name", "transfer_date", "company", "new_company", "department"],
		f,
	),
}


@frappe.whitelist()
def get_filter_options():
	return {
		"years": year_options(*DATE_FIELDS.items()),
		"months": month_options(),
		"departments": frappe.get_all("Department", pluck="name", order_by="name", limit_page_length=200),
		"designations": frappe.get_all("Designation", pluck="name", order_by="name", limit_page_length=200),
		"boarding_statuses": ["Pending", "In Process", "Completed"],
		"grievance_statuses": distinct_values("Employee Grievance", "status"),
		"event_statuses": distinct_values("Training Event", "event_status"),
	}


@frappe.whitelist()
def get_chart(chart: str, filters=None):
	return run_chart(CHARTS, chart, filters)


@frappe.whitelist()
def get_dashboard(filters=None):
	filters = parse_filters(filters)
	# Use calendar year so KPIs stay meaningful when the current month is quiet.
	start, end = year_bounds()
	company = filters.get("company")

	training_doctype = (
		"Training Event"
		if frappe.db.exists("DocType", "Training Event")
		else "Training Program"
		if frappe.db.exists("DocType", "Training Program")
		else None
	)
	training_date = None
	if training_doctype == "Training Event" and has_column("Training Event", "start_time"):
		training_date = "start_time"
	elif training_doctype and has_column(training_doctype, "creation"):
		training_date = "creation"

	metrics = {
		"onboardings": _count_in_month("Employee Onboarding", "date_of_joining", start, end, company),
		"separations": _count_in_month(
			"Employee Separation", "resignation_letter_date", start, end, company
		),
		"promotions": _count_in_month("Employee Promotion", "promotion_date", start, end, company),
		"transfers": _count_in_month("Employee Transfer", "transfer_date", start, end, company),
		"trainings": _count_in_month(training_doctype, training_date, start, end, company)
		if training_doctype
		else 0,
	}

	return {
		"metrics": metrics,
		**{key: build(filters) for key, build in CHARTS.items()},
	}
