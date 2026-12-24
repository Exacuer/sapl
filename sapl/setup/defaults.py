"""App setup helpers for Sapl HR."""

import frappe

from sapl.api.dashboard.common import DEFAULT_INTERVIEW_ROUNDS, LOCATIONS
from sapl.utils.compat import interview_round_doctype, interview_round_name_field

DEFAULT_SKILL = "General"

# (reason, scrap asset on return, description)
DEFAULT_RETURN_REASONS = (
	("Employee Exit", 0, "Asset returned because the employee left the company"),
	("Repair", 0, "Asset returned for repair"),
	("Scrapped", 1, "Asset returned to be scrapped"),
	("Other", 0, ""),
)

DEFAULT_ASSET_SOFTWARES = (
	("Microsoft Windows", "Licensed"),
	("Microsoft Office", "Licensed"),
	("Antivirus", "Licensed"),
	("Google Chrome", "Free"),
	("Mozilla Firefox", "Free"),
	("Adobe Acrobat Reader", "Free"),
	("7-Zip", "Free"),
	("AnyDesk", "Free / Licensed"),
	("Zoom", "Free / Licensed"),
	("Microsoft Teams", "Free / Licensed"),
)

# Sapl HR asset masters shown on the ERPNext "Assets" workspace
ASSET_WORKSPACE_LINKS = (
	"SAPL AWS Server Inventory",
	"SSL",
	"Domain management",
	"Asset Software",
	"Return Reason",
)


def after_migrate():
	ensure_genders()
	ensure_interview_rounds()
	ensure_employee_locations_note()
	ensure_return_reasons()
	ensure_asset_softwares()
	link_asset_masters_in_assets_workspace()
	from sapl.hr.job_application_disclaimer import ensure_job_application_disclaimer

	ensure_job_application_disclaimer()
	from sapl.hr.job_application_agency import ensure_job_application_agency

	ensure_job_application_agency()
	use_sapl_org_chart_in_sidebar()


def ensure_genders():
	for gender in ("Male", "Female", "Others"):
		if not frappe.db.exists("Gender", gender):
			doc = frappe.get_doc({"doctype": "Gender", "gender": gender})
			doc.insert(ignore_permissions=True)


def ensure_return_reasons():
	if not frappe.db.table_exists("Return Reason"):
		return

	for reason, scrap_asset, description in DEFAULT_RETURN_REASONS:
		if frappe.db.exists("Return Reason", reason):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Return Reason",
				"return_reason": reason,
				"scrap_asset": scrap_asset,
				"description": description,
			}
		)
		doc.insert(ignore_permissions=True)


def ensure_asset_softwares():
	if not frappe.db.table_exists("Asset Software"):
		return

	for application_name, license_type in DEFAULT_ASSET_SOFTWARES:
		if frappe.db.exists("Asset Software", application_name):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Asset Software",
				"application_name": application_name,
				"license_type": license_type,
			}
		)
		doc.insert(ignore_permissions=True)


def link_asset_masters_in_assets_workspace():
	if not frappe.db.exists("Workspace", "Assets"):
		return

	workspace = frappe.get_doc("Workspace", "Assets")
	existing = {link.link_to for link in workspace.links if link.type == "Link"}
	missing = [dt for dt in ASSET_WORKSPACE_LINKS if dt not in existing]
	if not missing:
		return

	if "SAPL Asset Masters" not in {link.label for link in workspace.links if link.type == "Card Break"}:
		workspace.append(
			"links",
			{"type": "Card Break", "label": "SAPL Asset Masters", "link_count": len(ASSET_WORKSPACE_LINKS)},
		)
		content = frappe.parse_json(workspace.content or "[]")
		content.append(
			{
				"id": frappe.generate_hash(length=10),
				"type": "card",
				"data": {"card_name": "SAPL Asset Masters", "col": 4},
			}
		)
		workspace.content = frappe.as_json(content)

	for dt in missing:
		workspace.append("links", {"type": "Link", "link_type": "DocType", "link_to": dt, "label": dt})

	workspace.flags.ignore_links = True
	workspace.save(ignore_permissions=True)


def ensure_default_skill():
	"""Interview Round requires at least one Expected Skill Set row."""
	if frappe.db.exists("Skill", DEFAULT_SKILL):
		return DEFAULT_SKILL

	# Skill is autonamed by skill_name in HRMS
	if frappe.db.exists("Skill", {"skill_name": DEFAULT_SKILL}):
		return frappe.db.get_value("Skill", {"skill_name": DEFAULT_SKILL}, "name")

	doc = frappe.get_doc(
		{
			"doctype": "Skill",
			"skill_name": DEFAULT_SKILL,
			"description": "Default skill for Sapl HR interview rounds",
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_interview_rounds():
	skill = ensure_default_skill()
	round_dt, name_field = interview_round_doctype(), interview_round_name_field()

	for round_name in DEFAULT_INTERVIEW_ROUNDS:
		if frappe.db.exists(round_dt, {name_field: round_name}):
			continue
		if frappe.db.exists(round_dt, round_name):
			continue

		doc = frappe.get_doc(
			{
				"doctype": round_dt,
				name_field: round_name,
				"expected_skill_set": [
					{
						"skill": skill,
						"description": "Default expected skill",
					}
				],
			}
		)
		doc.insert(ignore_permissions=True)


def ensure_employee_locations_note():
	"""Locations are Select options on custom fields; keep list in sync in docs."""
	_ = LOCATIONS


HRMS_ORG_CHART = "organizational-chart"
SAPL_ORG_CHART = "sapl-org-chart"


def use_sapl_org_chart_in_sidebar():
	"""HRMS v16 turned its Organizational Chart into a Frappe UI app, which the page_js
	override cannot reach; point the desk sidebar at Sapl's chart page instead.

	Sidebars are standard records re-synced from HRMS on every migrate, so this runs
	after each one. On v15 (classic page) nothing changes.
	"""
	if not frappe.db.exists("DocType", "Sidebar Item") or not frappe.db.exists("Page", SAPL_ORG_CHART):
		return
	if frappe.db.get_value("Page", HRMS_ORG_CHART, "type") != "Frappe UI":
		return
	rows = frappe.get_all(
		"Sidebar Item", filters={"link_type": "Page", "link_to": HRMS_ORG_CHART}, pluck="name"
	)
	for row in rows:
		frappe.db.set_value("Sidebar Item", row, "link_to", SAPL_ORG_CHART, update_modified=False)
	if rows:
		frappe.clear_cache()
