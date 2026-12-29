"""The site's "Asset" Client Script set Employee Name on every refresh, which marked assets
without a custodian as Not Saved (and showed Update) as soon as they were opened.

Asset Movement already keeps the name in sync on the server, so only the custodian handler is
kept. The script is rewritten only while it still has the refresh handler from the original.
"""

import re

import frappe

SCRIPT = "Asset"
REFRESH_HANDLER = re.compile(
	r"[ \t]*refresh: function\(frm\) \{\s*// Always sync when form is refreshed.*?(?=[ \t]*custodian: function\(frm\))",
	re.DOTALL,
)


def execute():
	script = frappe.db.get_value("Client Script", {"name": SCRIPT, "dt": "Asset"}, "script")
	if not script:
		return
	updated = REFRESH_HANDLER.sub("", script, count=1)
	if updated != script:
		frappe.db.set_value("Client Script", SCRIPT, "script", updated)
		frappe.clear_cache(doctype="Asset")
