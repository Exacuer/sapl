import frappe
from frappe import _
from frappe.utils import cint, get_system_timezone
from frappe.utils.jinja_globals import is_rtl

no_cache = 1


def get_context(context):
	frappe.db.commit()  # nosemgrep
	context.boot = get_boot()
	return context


@frappe.whitelist(methods=["POST"], allow_guest=True)
def get_context_for_dev():
	if not frappe.conf.developer_mode:
		frappe.throw(_("This method is only meant for developer mode"))
	return get_boot()


def get_boot():
	return frappe._dict(
		{
			"default_route": get_default_route(),
			"site_name": frappe.local.site,
			"csrf_token": frappe.sessions.get_csrf_token(),
			"setup_complete": cint(frappe.get_system_settings("setup_complete")),
			"session_user": frappe.session.user,
			"date_format": frappe.get_system_settings("date_format"),
			"time_format": frappe.get_system_settings("time_format"),
			"timezone": {
				"system": get_system_timezone(),
				"user": frappe.db.get_value("User", frappe.session.user, "time_zone")
				or get_system_timezone(),
			},
			"lang": frappe.local.lang,
			"dir": "rtl" if is_rtl() else "ltr",
			"apps": frappe.get_installed_apps(),
		}
	)


def get_default_route():
	return "/sapl_hr"
