app_name = "sapl"
app_title = "Sapl"
app_publisher = "hybrowlabs"
app_description = "Sapl"
app_email = "chinmay@hybrowlabs"
app_license = "mit"

fixtures = [
    "Custom Field",
    "Number Card",
    {
        "dt": "Property Setter",
        "filters": [
            [
                "name",
                "in",
                [
                    "Asset Movement-purpose-options",
                    "Asset-purchase_date-read_only_depends_on",
                    "Asset-purchase_date-allow_on_submit",
                    "Job Applicant-status-options",
                    "Interview-status-options",
                    "Asset Movement-main-track_changes",
                ],
            ]
        ],
    },
]

# Apps
# ------------------
# required_apps = []

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": "sapl",
		"logo": "/assets/sapl/desk/favicon.png",
		"title": "Sapl Hr",
		"route": "/sapl_hr",
		"has_permission": "sapl.api.permission.has_app_permission",
	}
]

boot_session = ["sapl.setup.boot.limit_desktop_apps"]

website_route_rules = [
	{"from_route": "/sapl_hr/<path:app_path>", "to_route": "sapl_hr"},
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/sapl/css/sapl.css"
# app_include_js = "/assets/sapl/js/sapl.js"

# include js, css files in header of web template
# web_include_css = "/assets/sapl/css/sapl.css"
# web_include_js = "/assets/sapl/js/sapl.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "sapl/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_list_js = {
	"Job Applicant": "public/js/job_applicant_list.js",
	"Interview": "public/js/interview_list.js",
	"Asset Repair": "public/js/asset_repair_list.js",
}
page_js = {"organizational-chart": "public/js/organizational_chart.js"}
doctype_js = {
    "Employee": "public/js/employee.js",
    "Job Offer": "public/js/job_offer.js",
    "Asset": "public/js/asset.js",
    "Asset Movement": "public/js/asset_movement.js",
    "Asset Repair": "public/js/asset_repair.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "sapl/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "sapl.utils.jinja_methods",
# 	"filters": "sapl.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "sapl.setup.install.before_install"
after_install = "sapl.setup.install.after_install"
after_migrate = "sapl.setup.defaults.after_migrate"

# Uninstallation
# ------------

# before_uninstall = "sapl.uninstall.before_uninstall"
# after_uninstall = "sapl.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "sapl.utils.before_app_install"
# after_app_install = "sapl.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "sapl.utils.before_app_uninstall"
# after_app_uninstall = "sapl.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "sapl.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Asset Movement": "sapl.overrides.asset_movement.CustomAssetMovement",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
    "Asset": {
        "before_validate": [
            "sapl.doc_events.asset.fill_from_item",
            "sapl.doc_events.asset.default_purchase_date",
            "sapl.doc_events.asset.set_barcode_no",
        ],
        "after_insert": "sapl.doc_events.asset.link_asset_request",
        "on_change": "sapl.doc_events.asset.sync_spare_flag",
        "before_update_after_submit": [
            "sapl.doc_events.asset.validate_purchase_date",
            "sapl.doc_events.asset.set_barcode_no",
        ],
    },
    "Asset Repair": {
        "before_validate": "sapl.doc_events.asset_repair.before_validate",
        "validate": [
            "sapl.doc_events.asset_repair.validate",
            "sapl.assets.lifecycle_checklist.validate",
        ],
        "after_insert": "sapl.doc_events.asset_repair.after_insert",
        # Frappe v15 also runs on_update when a document is submitted (Mark Repaired)
        "on_update": [
            "sapl.doc_events.asset_repair.on_update",
            "sapl.assets.lifecycle_checklist.on_update",
        ],
        "before_update_after_submit": "sapl.assets.lifecycle_checklist.before_update_after_submit",
        "on_update_after_submit": "sapl.assets.lifecycle_checklist.on_update",
        "on_cancel": "sapl.assets.lifecycle_checklist.sync_todos",
    },
    # Asset Lifecycle Template checklists (Asset Repair above)
    **{
        doctype: {
            "validate": "sapl.assets.lifecycle_checklist.validate",
            "on_update": "sapl.assets.lifecycle_checklist.on_update",
            "before_update_after_submit": "sapl.assets.lifecycle_checklist.before_update_after_submit",
            "on_update_after_submit": "sapl.assets.lifecycle_checklist.on_update",
            "on_cancel": "sapl.assets.lifecycle_checklist.sync_todos",
        }
        for doctype in ("Asset Request", "Asset Disposal Request")
    },
    "Asset Movement": {
        "validate": "sapl.doc_events.asset_movement.validate",
        "on_submit": "sapl.doc_events.asset_movement.on_submit",
        "on_cancel": "sapl.doc_events.asset_movement.on_cancel",
    },
    "Interview": {
        "on_update": "sapl.doc_events.interview.update_latest_interview_round",
        "on_submit": "sapl.doc_events.interview.update_latest_interview_round",
        "on_cancel": "sapl.doc_events.interview.update_latest_interview_round",
    },
    "Job Applicant": {
        "validate": "sapl.doc_events.job_applicant.validate",
    },
    "Employee Onboarding": {
        "validate": "sapl.hr.employee_onboarding_documents.copy_from_job_applicant",
    },
    "Employee": {
        # Rehire: fill the new profile from the previous record (sapl.hr.rehire)
        "before_insert": "sapl.hr.rehire.apply_rehire",
        "validate": "sapl.hr.rehire.validate",
        "after_insert": [
            "sapl.hr.employee_onboarding_documents.copy_attachments_to_employee",
            "sapl.hr.rehire.after_insert",
        ],
    },
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"sapl.tasks.all"
# 	],
# 	"daily": [
# 		"sapl.tasks.daily"
# 	],
# 	"hourly": [
# 		"sapl.tasks.hourly"
# 	],
# 	"weekly": [
# 		"sapl.tasks.weekly"
# 	],
# 	"monthly": [
# 		"sapl.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "sapl.setup.install.before_tests"

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
	"hrms.hr.doctype.employee_onboarding.employee_onboarding.make_employee": "sapl.sapl.overrides.employee.make_employee"
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "sapl.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["sapl.utils.before_request"]
# after_request = ["sapl.utils.after_request"]

# Job Events
# ----------
# before_job = ["sapl.utils.before_job"]
# after_job = ["sapl.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"sapl.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

