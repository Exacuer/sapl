"""Default Asset Lifecycle Templates were created with the installing user's default company.

Templates for one company never match another company's documents, so on a site whose
default company is not the one using the asset processes no checklist was ever added.
Clear the company on the default templates nobody has edited since they were created.
"""

import frappe

from sapl.patches.asset_lifecycle_templates import DEFAULT_TEMPLATES


def execute():
	for name in DEFAULT_TEMPLATES:
		values = frappe.db.get_value(
			"Asset Lifecycle Template", name, ["company", "creation", "modified"], as_dict=True
		)
		if values and values.company and values.creation == values.modified:
			frappe.db.set_value("Asset Lifecycle Template", name, "company", None, update_modified=False)
