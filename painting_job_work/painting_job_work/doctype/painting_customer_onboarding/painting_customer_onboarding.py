"""Painting Customer Onboarding — one-form wizard.

On submit, creates Customer + Contact + Address + customer-owned Warehouse
in a single transaction. On cancel, deletes those records (revert).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class PaintingCustomerOnboarding(Document):
	def validate(self):
		if self.docstatus == 0 and self.status not in (None, "", "Draft"):
			self.status = "Draft"

	def on_submit(self):
		log = []
		try:
			customer = self._create_customer(log)
			warehouse = self._create_customer_warehouse(customer, log)
			address = self._create_address(customer, log)
			contact = self._create_contact(customer, log)
		except Exception:
			frappe.db.rollback()
			raise

		self.db_set("customer", customer)
		self.db_set("customer_warehouse", warehouse)
		self.db_set("address", address)
		self.db_set("contact", contact)
		self.db_set("created_on", now_datetime())
		self.db_set("status", "Completed")
		self.db_set("notes", "\n".join(log))

	def on_cancel(self):
		"""Revert: delete every record we created, in reverse dependency order."""
		log = list(filter(None, (self.notes or "").split("\n")))
		deleted = []

		def safe_delete(doctype, name):
			if not name or not frappe.db.exists(doctype, name):
				return
			try:
				frappe.delete_doc(doctype, name, force=1, ignore_permissions=True, delete_permanently=True)
				deleted.append(f"deleted {doctype}: {name}")
			except Exception as exc:
				deleted.append(f"FAILED to delete {doctype} {name}: {exc}")

		safe_delete("Contact", self.contact)
		safe_delete("Address", self.address)
		safe_delete("Warehouse", self.customer_warehouse)
		safe_delete("Customer", self.customer)

		log.append("--- REVERTED ---")
		log.extend(deleted)
		self.db_set("notes", "\n".join(log))
		self.db_set("status", "Reverted")

	# ----- creation helpers -----

	def _create_customer(self, log):
		if frappe.db.exists("Customer", {"customer_name": self.customer_name}):
			frappe.throw(_("Customer {0} already exists — pick a different name or open the existing record.").format(self.customer_name))

		def _leaf(doctype, preferred):
			if preferred and frappe.db.get_value(doctype, preferred, "is_group") == 0:
				return preferred
			leaf = frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="lft")
			if not leaf:
				frappe.throw(_("No non-group {0} exists. Create one first.").format(doctype))
			return leaf

		doc = frappe.get_doc({
			"doctype": "Customer",
			"customer_name": self.customer_name,
			"customer_type": self.customer_type or "Company",
			"customer_group": _leaf("Customer Group", self.customer_group),
			"territory": _leaf("Territory", self.territory),
			"tax_id": self.tax_id or None,
			"pan": self.pan or None,
		}).insert(ignore_permissions=True)
		log.append(f"created Customer: {doc.name}")
		return doc.name

	def _create_customer_warehouse(self, customer, log):
		company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
		if not company:
			frappe.throw(_("No default Company set. Complete the ERPNext setup wizard first."))

		abbr = frappe.db.get_value("Company", company, "abbr")
		wh_label = f"{self.customer_name} Stock"
		wh_name = f"{wh_label} - {abbr}"
		if frappe.db.exists("Warehouse", wh_name):
			log.append(f"Warehouse {wh_name} already exists — linking it to the new customer")
			frappe.db.set_value("Warehouse", wh_name, "customer", customer)
			return wh_name

		doc = frappe.get_doc({
			"doctype": "Warehouse",
			"warehouse_name": wh_label,
			"company": company,
			"customer": customer,
			"is_group": 0,
		}).insert(ignore_permissions=True)
		log.append(f"created Warehouse: {doc.name}")
		return doc.name

	def _create_address(self, customer, log):
		if not self.address_line_1 and not self.city:
			log.append("skipped Address (no address_line_1 / city provided)")
			return None
		doc = frappe.get_doc({
			"doctype": "Address",
			"address_title": self.customer_name,
			"address_type": "Billing",
			"address_line1": self.address_line_1 or "-",
			"address_line2": self.address_line_2 or None,
			"city": self.city or "-",
			"state": self.state or None,
			"pincode": self.pincode or None,
			"country": self.country or "India",
			"gstin": self.gstin or None,
			"is_primary_address": 1,
			"is_shipping_address": 1,
			"links": [{"link_doctype": "Customer", "link_name": customer}],
		}).insert(ignore_permissions=True)
		log.append(f"created Address: {doc.name}")
		return doc.name

	def _create_contact(self, customer, log):
		if not self.contact_first_name and not self.contact_email and not self.contact_mobile:
			log.append("skipped Contact (no name / email / mobile provided)")
			return None
		payload = {
			"doctype": "Contact",
			"first_name": self.contact_first_name or self.customer_name,
			"last_name": self.contact_last_name or None,
			"is_primary_contact": 1,
			"links": [{"link_doctype": "Customer", "link_name": customer}],
		}
		if self.contact_email:
			payload["email_ids"] = [{"email_id": self.contact_email, "is_primary": 1}]
		if self.contact_mobile:
			payload["phone_nos"] = [{"phone": self.contact_mobile, "is_primary_mobile_no": 1, "is_primary_phone": 1}]
		doc = frappe.get_doc(payload).insert(ignore_permissions=True)
		log.append(f"created Contact: {doc.name}")
		return doc.name
