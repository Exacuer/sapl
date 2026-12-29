"""Set-up that must also happen on a fresh install.

`bench install-app` marks every patch in patches.txt as done without running it, so
the masters those patches create (asset workflows, lifecycle templates, workspace
cards, recruitment stages, web forms ...) would never exist on a new site. These
patches are idempotent, so they are run here after install, and once more by
`sapl.patches.run_setup_patches` on sites that were installed before this hook existed.
"""

import frappe
from frappe.modules.utils import sync_customizations
from frappe.utils.fixtures import sync_fixtures

SETUP_PATCHES = (
	"sapl.patches.ensure_dashboard_masters",
	"sapl.patches.link_sapl_hr_dashboards_in_hr_workspace",
	"sapl.patches.add_job_application_disclaimer",
	"sapl.patches.add_job_application_documents",
	"sapl.patches.job_application_documents_grid",
	"sapl.patches.add_employee_onboarding_documents",
	"sapl.patches.asset_spare_and_item_name",
	"sapl.patches.asset_hardware_configuration",
	"sapl.patches.asset_repair_workflow",
	"sapl.patches.asset_lifecycle_workflows",
	"sapl.patches.asset_management_workspace",
	"sapl.patches.asset_management_dashboard",
	"sapl.patches.recruitment_offer_statuses",
	"sapl.patches.asset_lifecycle_templates",
	"sapl.patches.rehire_prerequisites",
	"sapl.patches.asset_workspace_reports",
	"sapl.patches.employee_register_form_i",
	"sapl.patches.asset_request_without_purchase",
	"sapl.patches.asset_software_section",
	"sapl.patches.employee_register_in_lifecycle_workspace",
	# Data backfills, for sites that already had records when the app was installed
	"sapl.patches.backfill_current_interview_round",
	"sapl.patches.sync_asset_employee_name",
	"sapl.patches.backfill_asset_purchase_date",
	"sapl.patches.asset_barcode_no",
	"sapl.patches.v1_0.stop_asset_form_unsaved_on_open",
)


def run_setup_patches():
	# Frappe syncs fixtures and <module>/custom/*.json only after after_install (and after
	# patches on migrate), but the set-up below needs those custom fields to exist
	sync_fixtures("sapl")
	sync_customizations("sapl")
	frappe.clear_cache()

	for patch in SETUP_PATCHES:
		frappe.get_attr(f"{patch}.execute")()
		frappe.db.commit()


def after_install():
	run_setup_patches()
