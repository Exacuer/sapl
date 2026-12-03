"""Interview helpers: position (job title) names for filters."""

from __future__ import annotations

import re
from collections import Counter

import frappe

POSITION_FIELD = "custom_job_title_"


def _position_key(title: str) -> str:
	# "Executive-Operations Support", "Executive Operations Support " and
	# "Sales Co-Ordinator" / "Sales Coordinator" collapse to the same key
	return re.sub(r"[^a-z0-9]", "", (title or "").lower())


def position_groups() -> dict[str, dict]:
	"""Interview positions grouped by normalised name.

	Returns {key: {"label", "values", "count"}} where `values` are the raw
	stored job titles that belong to the position. Raw values that are a Job
	Opening ID (e.g. HR-OPN-2024-0018) are shown under that opening's title.
	"""
	if not frappe.db.has_column("Interview", POSITION_FIELD):
		return {}
	rows = frappe.db.sql(
		f"""
		SELECT `{POSITION_FIELD}` AS value, COUNT(name) AS count
		FROM `tabInterview`
		WHERE IFNULL(`{POSITION_FIELD}`, '') != ''
		GROUP BY `{POSITION_FIELD}`
		""",
		as_dict=True,
	)
	opening_titles = dict(frappe.get_all("Job Opening", fields=["name", "job_title"], as_list=True))

	groups: dict[str, dict] = {}
	for r in rows:
		title = " ".join((opening_titles.get(r.value.strip()) or r.value).split())
		key = _position_key(title)
		if not key:
			continue
		group = groups.setdefault(key, {"labels": Counter(), "values": [], "count": 0})
		group["labels"][title] += r.count
		group["values"].append(r.value)
		group["count"] += r.count

	return {
		key: {
			"label": g["labels"].most_common(1)[0][0],
			"values": sorted(g["values"]),
			"count": g["count"],
		}
		for key, g in groups.items()
	}


def position_values(key: str) -> list[str]:
	"""Raw job titles stored on Interviews for a position key."""
	return position_groups().get(key, {}).get("values", [])


@frappe.whitelist()
def get_position_options():
	return sorted(
		(
			{"value": key, "label": g["label"], "values": g["values"], "count": g["count"]}
			for key, g in position_groups().items()
		),
		key=lambda o: o["label"].lower(),
	)
