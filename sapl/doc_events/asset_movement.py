import frappe
from frappe.utils import cint, getdate

from erpnext.assets.doctype.asset.depreciation import restore_asset, scrap_asset


def validate(doc, method):
    """Tick Return to Company when the purpose is Return to Company."""
    if doc.purpose == "Return to Company":
        doc.custom_is_return = 1

    set_item_name(doc)


def set_item_name(doc):
    """Item name(s) and barcode(s) of the moved assets, shown in the Asset Movement list view."""
    names, barcodes = [], []
    for row in doc.assets:
        if not row.asset:
            continue
        item_name, barcode = frappe.db.get_value("Asset", row.asset, ["item_name", "custom_barcode_no"])
        name = item_name or row.asset_name
        if name and name not in names:
            names.append(name)
        if barcode and barcode not in barcodes:
            barcodes.append(barcode)

    doc.custom_item_name = ", ".join(names)[:140] or None
    doc.custom_barcode_no = ", ".join(barcodes)[:140] or None


def on_submit(doc, method):
    """
    Keep Asset employee name in sync with the custodian that
    Asset Movement sets (Issue, Receipt, Transfer, Return...).
    """
    update_employee_name(doc)

    if cint(doc.get("custom_is_return")):
        scrap_returned_assets(doc)

    update_spare_status(doc)


def on_cancel(doc, method):
    """Restore assets that were scrapped by this return movement."""
    if should_scrap(doc):
        for row in doc.assets:
            if frappe.db.get_value("Asset", row.asset, "status") == "Scrapped":
                restore_asset(row.asset)

    update_employee_name(doc)
    update_spare_status(doc)


def update_employee_name(doc):
    # Asset Movement has already set the latest custodian on the Asset
    for row in doc.assets:
        if not row.asset:
            continue

        set_asset_employee_name(row.asset)


def set_asset_employee_name(asset):
    custodian = frappe.db.get_value("Asset", asset, "custodian")
    employee_name = frappe.db.get_value("Employee", custodian, "employee_name") if custodian else None

    frappe.db.set_value("Asset", asset, "custom_employee_name", employee_name)


def should_scrap(doc):
    return cint(doc.get("custom_is_return")) and doc.get("custom_return_reason") and cint(
        frappe.db.get_value("Return Reason", doc.custom_return_reason, "scrap_asset")
    )


def scrap_returned_assets(doc):
    """
    Scrap assets returned with a reason marked "Scrap Asset on Return".
    Uses ERPNext's scrap_asset, which posts the scrap Journal Entry and
    sets the asset status to Scrapped (what the Scrapped list/reports use).
    """
    if not should_scrap(doc):
        return

    for row in doc.assets:
        scrap_asset(row.asset, getdate(doc.transaction_date))


def update_spare_status(doc):
    for row in doc.assets:
        if row.asset:
            set_asset_spare_status(row.asset)


def set_asset_spare_status(asset):
    """
    An asset is Spare when nobody holds it and its latest submitted movement
    is a Return to Company whose reason is marked "Mark Asset as Spare on Return"
    (e.g. Employee Exit). Issuing it again, cancelling the return or scrapping
    it clears the flag. Recomputed from history so cancels stay consistent.
    """
    status, custodian = frappe.db.get_value("Asset", asset, ["status", "custodian"])

    is_spare = 0
    if not custodian and status not in ("Draft", "Scrapped", "Sold"):
        last = frappe.db.sql(
            """
            SELECT am.purpose, am.custom_return_reason
            FROM `tabAsset Movement Item` ami
            JOIN `tabAsset Movement` am ON am.name = ami.parent
            WHERE ami.asset = %s AND am.docstatus = 1
            ORDER BY am.transaction_date DESC, am.creation DESC
            LIMIT 1
            """,
            asset,
            as_dict=True,
        )
        if last and last[0].purpose == "Return to Company" and last[0].custom_return_reason:
            is_spare = cint(
                frappe.db.get_value("Return Reason", last[0].custom_return_reason, "mark_as_spare")
            )

    frappe.db.set_value("Asset", asset, "custom_is_spare_asset", is_spare, update_modified=False)
