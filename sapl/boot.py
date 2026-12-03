"""Desk boot tweaks for Sapl users."""

import frappe
from frappe import _

SAPL_COMPANY_ABBR = "SAPL"
ASSETS_ROUTE = "/desk/assets"


def is_sapl_employee(user: str | None = None) -> bool:
	"""An active employee of the SAPL company. System Managers are left out so admins keep every app."""
	user = user or frappe.session.user
	if user in ("Administrator", "Guest") or "System Manager" in frappe.get_roles(user):
		return False
	company = frappe.db.get_value("Company", {"abbr": SAPL_COMPANY_ABBR}, "name")
	return bool(
		company and frappe.db.exists("Employee", {"user_id": user, "company": company, "status": "Active"})
	)


def limit_desktop_apps(bootinfo):
	"""SAPL employees see only the Sapl HR and Assets tiles on the v16 apps screen.

	v16 builds `bootinfo.app_data` (one tile per app) before boot_session hooks run. Other apps'
	tiles are hidden the way v16 hides an app the user may not open (`on_apps_screen`), so their
	routes and labels keep working; ERPNext's tile, which holds the Assets module, is shown as
	"Assets". v15 has no app_data, so nothing changes there. Other users are untouched.
	"""
	app_data = bootinfo.get("app_data")
	if not app_data or not is_sapl_employee():
		return

	for app in app_data:
		if app.get("app_name") == "sapl":
			continue
		if app.get("app_name") == "erpnext" and frappe.has_permission("Asset", "read"):
			app.update(
				on_apps_screen=True,
				app_title=_("Assets"),
				app_route=ASSETS_ROUTE,
				app_logo_url="/assets/sapl/images/assets-logo.svg",
			)
		else:
			app["on_apps_screen"] = False
