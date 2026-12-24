"""Asset form: the software fields get their own "Software Details" section below the
asset details, so the first section's two columns are balanced."""

import frappe
from frappe.utils.fixtures import sync_fixtures

from sapl.utils.form_layout import move_fields

MOVES = [
	("custom_software_section", "disposal_date"),
	("custom_operating_systems_name", "custom_software_section"),
	("custom_ms_office_license_key", "custom_operating_systems_name"),
	("custom_software_cb", "custom_ms_office_license_key"),
	("custom_installed_software", "custom_software_cb"),
	("custom_software_table_section", "custom_installed_software"),
	("custom_softwares_", "custom_software_table_section"),
]


def execute():
	sync_fixtures("sapl")
	move_fields("Asset", MOVES)
	frappe.clear_cache(doctype="Asset")
