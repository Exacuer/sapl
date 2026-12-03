import frappe
from frappe.utils.fixtures import sync_fixtures

# Asset Categories that get RAM / Storage / Windows License / Other specs fields
HARDWARE_CATEGORIES = (
	"Laptop",
	"Rented laptops",
	"Client Laptop",
	"Office Equipements Desktops",
	"Tablet",
)


def execute():
	# Custom fields are synced after patches; create them now so the columns exist
	sync_fixtures("sapl")

	for name in HARDWARE_CATEGORIES:
		if frappe.db.exists("Asset Category", name):
			frappe.db.set_value(
				"Asset Category", name, "custom_track_hardware_configuration", 1, update_modified=False
			)

	# Refresh the fetched flag on existing Items and Assets
	for doctype in ("Item", "Asset"):
		frappe.db.sql(
			f"""
			UPDATE `tab{doctype}` d
			LEFT JOIN `tabAsset Category` ac ON ac.name = d.asset_category
			SET d.custom_track_hardware_configuration = IFNULL(ac.custom_track_hardware_configuration, 0)
			"""
		)
