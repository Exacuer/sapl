import frappe


@frappe.whitelist()
def get_user():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw("Not permitted", frappe.PermissionError)

	user_doc = frappe.db.get_value(
		"User",
		user,
		["name", "full_name", "user_image", "username"],
		as_dict=True,
	)

	return {
		"user_id": user,
		"user_name": user_doc.full_name if user_doc else user,
		"username": user_doc.username if user_doc else user,
		"user_image": user_doc.user_image if user_doc else None,
		"has_desk_access": True,
	}
