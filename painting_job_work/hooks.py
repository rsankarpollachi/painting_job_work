app_name = "painting_job_work"
app_title = "Painting Job Work"
app_publisher = "Factryfact"
app_description = "Painting job-work management built on ERPNext Inward Subcontracting"
app_email = "factryfact.com@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "painting_job_work",
# 		"logo": "/assets/painting_job_work/logo.png",
# 		"title": "Painting Job Work",
# 		"route": "/painting_job_work",
# 		"has_permission": "painting_job_work.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/painting_job_work/css/painting_job_work.css"
# app_include_js = "/assets/painting_job_work/js/painting_job_work.js"

# include js, css files in header of web template
# web_include_css = "/assets/painting_job_work/css/painting_job_work.css"
# web_include_js = "/assets/painting_job_work/js/painting_job_work.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "painting_job_work/public/scss/website"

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
# app_include_icons = "painting_job_work/public/icons.svg"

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

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "painting_job_work.utils.jinja_methods",
# 	"filters": "painting_job_work.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "painting_job_work.install.before_install"
after_install = "painting_job_work.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "painting_job_work.uninstall.before_uninstall"
# after_uninstall = "painting_job_work.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "painting_job_work.utils.before_app_install"
# after_app_install = "painting_job_work.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "painting_job_work.utils.before_app_uninstall"
# after_app_uninstall = "painting_job_work.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "painting_job_work.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "painting_job_work.notifications.get_notification_config"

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

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Delivery Note": {
		"on_submit": "painting_job_work.overrides.delivery_note.on_submit",
		"on_cancel": "painting_job_work.overrides.delivery_note.on_cancel",
	},
	"Job Card": {
		"validate": "painting_job_work.overrides.job_card.validate",
		"on_submit": "painting_job_work.overrides.job_card.on_submit",
		"on_update_after_submit": "painting_job_work.overrides.job_card.on_update_after_submit",
		"on_cancel": "painting_job_work.overrides.job_card.on_cancel",
	},
	"Subcontracting Inward Order": {
		"before_insert": "painting_job_work.overrides.scio.before_insert",
	},
	"Quotation": {
		"before_insert": "painting_job_work.overrides.quotation.before_insert",
		"validate": "painting_job_work.overrides.quotation.validate",
	},
}

fixtures = [
	{
		"dt": "Custom Field",
		"filters": [
			["name", "in", [
				"Delivery Note-subcontracting_inward_order",
				"Delivery Note-painting_photos_section",
				"Delivery Note-before_photo",
				"Delivery Note-painting_photos_col_break",
				"Delivery Note-after_photo",
				"Delivery Note-painting_photo_notes",
				"Delivery Note Item-scio_detail",
				"Item-painting_section",
				"Item-paint_color",
				"Item-paint_finish",
				"Item-requires_primer",
				"Item-painting_col_break",
				"Item-coats_required",
				"Item-paint_qty_per_unit",
				"Item-dry_time_hours_per_coat",
				"Item-paint_notes",
				"Item-min_painting_qty",
				"Operation-painting_section",
				"Operation-painting_stage",
				"Operation-default_paint_item",
				"Operation-default_paint_warehouse",
				"Operation-default_dry_time_hours",
				"Job Card-painting_section",
				"Job Card-painting_stage",
				"Job Card-paint_item",
				"Job Card-paint_warehouse",
				"Job Card-paint_qty",
				"Job Card-painting_col_break",
				"Job Card-dry_time_hours",
				"Job Card-dry_until",
				"Job Card-paint_consumption_se",
			]],
		],
	},
	{
		"dt": "Print Format",
		"filters": [["name", "in", ["Painting Proposal", "Painting Job Card"]]],
	},
	{
		"dt": "Report",
		"filters": [["name", "in", ["Customer Owned Stock", "Job Aging By Stage", "Paint Consumption By SKU"]]],
	},
	{
		"dt": "Notification",
		"filters": [["name", "in", [
			"Painting Proposal Sent",
			"Painting Proposal Approved",
			"Painting Material Received",
			"Painting Ready For Dispatch",
			"Painting Invoiced",
		]]],
	},
	{
		"dt": "Workspace",
		"filters": [["name", "in", ["Painting Workflow"]]],
	},
]

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"painting_job_work.tasks.all"
# 	],
# 	"daily": [
# 		"painting_job_work.tasks.daily"
# 	],
# 	"hourly": [
# 		"painting_job_work.tasks.hourly"
# 	],
# 	"weekly": [
# 		"painting_job_work.tasks.weekly"
# 	],
# 	"monthly": [
# 		"painting_job_work.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "painting_job_work.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "painting_job_work.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "painting_job_work.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "painting_job_work.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["painting_job_work.utils.before_request"]
# after_request = ["painting_job_work.utils.after_request"]

# Job Events
# ----------
# before_job = ["painting_job_work.utils.before_job"]
# after_job = ["painting_job_work.utils.after_job"]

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
# 	"painting_job_work.auth.validate"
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

