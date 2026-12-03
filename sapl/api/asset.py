import frappe

@frappe.whitelist()
def submit_asset_to_company(asset, return_reason, description=None):
    asset_doc = frappe.get_doc("Asset", asset)

    from_employee = asset_doc.custodian
    to_location = asset_doc.location

    # For anything except "Other", pull the description from the Return Reason master
    if return_reason != "Other":
        description = frappe.db.get_value("Return Reason", return_reason, "description")

    movement = frappe.new_doc("Asset Movement")
    movement.purpose = "Return to Company"
    movement.company = asset_doc.company
    movement.custom_is_return = 1
    movement.custom_return_reason = return_reason
    movement.custom_return_details = description

    movement.append("assets", {
        "asset": asset_doc.name,
        "asset_name": asset_doc.asset_name,
        "from_employee": from_employee,
        "target_location": to_location
    })

    # Leave as Draft — user reviews and submits from the Asset Movement form.
    # Custodian is cleared by Asset Movement on_submit.
    movement.insert()

    return movement.name