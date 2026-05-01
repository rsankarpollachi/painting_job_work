import frappe


no_cache = 1


def get_context(context):
	context.no_cache = 1
	context.show_sidebar = False
	context.title = "Painting Job Work — Flow"
	context.user = frappe.session.user
	return context
