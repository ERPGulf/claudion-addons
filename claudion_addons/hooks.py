app_name = "claudion_addons"
app_title = "claudion-addons"
app_publisher = "ERPGulf"
app_description = "General addons for Claudion.com clients"
app_email = "support@ERPGulf.com"
app_license = "mit"

# Every feature lives in its own folder under claudion_addons/ and is wired in here.
#
#   quotation_fields/             Cost Center, Project and Sales Team on Quotation
#   purchase_invoice_date_check/  Purchase invoice date check: block or warn
#   supplier_payment_request/     Supplier Payment Request
#   petty_cash/                   Petty cash / imprest funds
#   claudion_addons/              Claudion Add-on Settings, Customer Statement of Account

before_install = [
    "claudion_addons.petty_cash.patches.create_custodian_role.create_role",
]
after_install = [
    "claudion_addons.quotation_fields.custom_fields.setup_custom_fields",
    "claudion_addons.supplier_payment_request.setup.after_install",
    "claudion_addons.petty_cash.setup.after_install",
]
after_migrate = [
    "claudion_addons.quotation_fields.custom_fields.setup_custom_fields",
    "claudion_addons.supplier_payment_request.setup.setup_custom_fields",
    "claudion_addons.petty_cash.setup.setup",
]

doc_events = {
    "Quotation": {
        "validate": "claudion_addons.quotation_fields.quotation.set_sales_contributions",
    },
    # Keeps each Supplier Payment Request row in step with its Payment Entry.
    "Payment Entry": {
        "on_submit": "claudion_addons.supplier_payment_request.payment_entries.on_payment_entry_submit",
        "on_cancel": "claudion_addons.supplier_payment_request.payment_entries.on_payment_entry_cancel",
        "on_trash": "claudion_addons.supplier_payment_request.payment_entries.on_payment_entry_trash",
        # Petty cash: paying from / into a fund's cash account (controls.py)
        "validate": "claudion_addons.petty_cash.controls.payment_entry_validate",
        "before_submit": "claudion_addons.petty_cash.controls.payment_entry_before_submit",
    },
    # Petty cash: a fund's cash account is posted only through a Petty Cash Entry
    "Journal Entry": {
        "validate": "claudion_addons.petty_cash.controls.journal_entry_validate",
        "before_cancel": "claudion_addons.petty_cash.controls.journal_entry_before_cancel",
    },
}

# Petty cash: a custodian sees only his own funds (petty_cash/permissions.py)
permission_query_conditions = {
    "Petty Cash Fund": "claudion_addons.petty_cash.permissions.fund_query",
    "Petty Cash Entry": "claudion_addons.petty_cash.permissions.entry_query",
    "Petty Cash Count": "claudion_addons.petty_cash.permissions.count_query",
}
has_permission = {
    "Petty Cash Fund": "claudion_addons.petty_cash.permissions.has_permission",
    "Petty Cash Entry": "claudion_addons.petty_cash.permissions.has_permission",
    "Petty Cash Count": "claudion_addons.petty_cash.permissions.has_permission",
}

# Petty cash: one daily email of what needs attention; sends nothing until a role is set
# in Petty Cash Settings (petty_cash/alerts.py)
scheduler_events = {
    "daily": ["claudion_addons.petty_cash.alerts.send_daily_alert"],
}

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "claudion_addons",
# 		"logo": "/assets/claudion_addons/logo.png",
# 		"title": "claudion-addons",
# 		"route": "/claudion_addons",
# 		"has_permission": "claudion_addons.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/claudion_addons/css/claudion_addons.css"
# app_include_js = "/assets/claudion_addons/js/claudion_addons.js"

# include js, css files in header of web template
# web_include_css = "/assets/claudion_addons/css/claudion_addons.css"
# web_include_js = "/assets/claudion_addons/js/claudion_addons.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "claudion_addons/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "claudion_addons/public/icons.svg"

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
# 	"methods": "claudion_addons.utils.jinja_methods",
# 	"filters": "claudion_addons.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "claudion_addons.install.before_install"
# after_install = "claudion_addons.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "claudion_addons.uninstall.before_uninstall"
# after_uninstall = "claudion_addons.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "claudion_addons.utils.before_app_install"
# after_app_install = "claudion_addons.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "claudion_addons.utils.before_app_uninstall"
# after_app_uninstall = "claudion_addons.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "claudion_addons.notifications.get_notification_config"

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

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"claudion_addons.tasks.all"
# 	],
# 	"daily": [
# 		"claudion_addons.tasks.daily"
# 	],
# 	"hourly": [
# 		"claudion_addons.tasks.hourly"
# 	],
# 	"weekly": [
# 		"claudion_addons.tasks.weekly"
# 	],
# 	"monthly": [
# 		"claudion_addons.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "claudion_addons.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "claudion_addons.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "claudion_addons.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["claudion_addons.utils.before_request"]
# after_request = ["claudion_addons.utils.after_request"]

# Job Events
# ----------
# before_job = ["claudion_addons.utils.before_job"]
# after_job = ["claudion_addons.utils.after_job"]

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
# 	"claudion_addons.auth.validate"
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
override_doctype_class = {
    "Purchase Invoice": "claudion_addons.purchase_invoice_date_check.purchase_invoice.CustomPurchaseInvoice",
}

