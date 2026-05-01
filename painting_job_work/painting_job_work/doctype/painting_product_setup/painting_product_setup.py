"""Painting Product Setup — one-form wizard.

On submit, creates Raw Item + FG Item + Service Item + BOM (3 painting
operations) + Subcontracting BOM in a single transaction. On cancel,
deletes those records (revert).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime


STAGE_OPERATIONS = [
	("Primer", "Paint - Primer", "primer_item"),
	("Base", "Paint - Base", "base_coat_item"),
	("Topcoat", "Paint - Topcoat", "topcoat_item"),
]


class PaintingProductSetup(Document):
	def validate(self):
		if self.docstatus == 0 and self.status not in (None, "", "Draft"):
			self.status = "Draft"
		self._validate_paint_stock_linked()

	def _validate_paint_stock_linked(self):
		if self.docstatus != 0:
			return
		# Require the three paint items if coats_required > 0. Warn only; allow submit
		# so ops can set up a dry-test product without paint stock.
		missing = [field for stage, op, field in STAGE_OPERATIONS if not self.get(field)]
		if missing and (self.coats_required or 0) > 0:
			msg = _("Paint stock items are not all set: {0}. The BOM will be created without those paint consumption rows.").format(", ".join(missing))
			frappe.msgprint(msg, alert=True, indicator="orange")

	def on_submit(self):
		log = []
		try:
			raw_item = self._create_raw_item(log)
			fg_item = self._create_fg_item(log)
			service_item = self._create_service_item(log)
			bom = self._create_bom(fg_item, raw_item, log)
			scbom = self._create_subcontracting_bom(fg_item, raw_item, service_item, log)
		except Exception:
			frappe.db.rollback()
			raise

		self.db_set("raw_item", raw_item)
		self.db_set("fg_item", fg_item)
		self.db_set("service_item", service_item)
		self.db_set("bom", bom)
		self.db_set("subcontracting_bom", scbom)
		self.db_set("created_on", now_datetime())
		self.db_set("status", "Completed")
		self.db_set("notes", "\n".join(log))

	def on_cancel(self):
		log = list(filter(None, (self.notes or "").split("\n")))
		deleted = []

		def safe_delete(doctype, name):
			if not name or not frappe.db.exists(doctype, name):
				return
			try:
				doc = frappe.get_doc(doctype, name)
				if getattr(doc, "docstatus", 0) == 1:
					doc.cancel()
				frappe.delete_doc(doctype, name, force=1, ignore_permissions=True, delete_permanently=True)
				deleted.append(f"deleted {doctype}: {name}")
			except Exception as exc:
				deleted.append(f"FAILED to delete {doctype} {name}: {exc}")

		# Subcontracting BOM first (references FG + service item); then BOM; then items
		safe_delete("Subcontracting BOM", self.subcontracting_bom)
		safe_delete("BOM", self.bom)
		safe_delete("Item", self.service_item)
		safe_delete("Item", self.fg_item)
		safe_delete("Item", self.raw_item)

		log.append("--- REVERTED ---")
		log.extend(deleted)
		self.db_set("notes", "\n".join(log))
		self.db_set("status", "Reverted")

	# ----- creation helpers -----

	def _item_defaults(self):
		company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
		if not company:
			frappe.throw(_("No default Company set."))
		return company

	def _create_raw_item(self, log):
		if frappe.db.exists("Item", self.raw_item_code):
			log.append(f"raw Item {self.raw_item_code} already exists — reusing")
			return self.raw_item_code
		doc = frappe.get_doc({
			"doctype": "Item",
			"item_code": self.raw_item_code,
			"item_name": f"{self.product_label} (raw)",
			"item_group": "Raw Material",
			"stock_uom": self.stock_uom,
			"is_stock_item": 1,
			"is_purchase_item": 0,
			"is_sales_item": 0,
			"is_customer_provided_item": 1,
			"customer": self.customer,
			"include_item_in_manufacturing": 1,
		}).insert(ignore_permissions=True)
		log.append(f"created raw Item: {doc.name}")
		return doc.name

	def _create_fg_item(self, log):
		if frappe.db.exists("Item", self.fg_item_code):
			log.append(f"FG Item {self.fg_item_code} already exists — reusing")
			return self.fg_item_code
		doc = frappe.get_doc({
			"doctype": "Item",
			"item_code": self.fg_item_code,
			"item_name": f"{self.product_label} (painted)",
			"item_group": "Products",
			"stock_uom": self.stock_uom,
			"is_stock_item": 1,
			"is_sub_contracted_item": 1,
			"include_item_in_manufacturing": 1,
			"paint_color": self.paint_color,
			"paint_finish": self.finish,
			"requires_primer": self.requires_primer,
			"coats_required": self.coats_required,
			"paint_qty_per_unit": self.paint_qty_per_unit,
			"dry_time_hours_per_coat": self.dry_time_hours_per_coat,
			"min_painting_qty": self.min_qty,
		}).insert(ignore_permissions=True)
		log.append(f"created FG Item: {doc.name}")
		return doc.name

	def _create_service_item(self, log):
		if frappe.db.exists("Item", self.service_item_code):
			log.append(f"service Item {self.service_item_code} already exists — reusing")
			return self.service_item_code
		doc = frappe.get_doc({
			"doctype": "Item",
			"item_code": self.service_item_code,
			"item_name": f"{self.product_label} Painting Service",
			"item_group": "Services",
			"stock_uom": self.uom,
			"is_stock_item": 0,
		}).insert(ignore_permissions=True)
		log.append(f"created service Item: {doc.name}")
		return doc.name

	def _create_bom(self, fg_item, raw_item, log):
		company = self._item_defaults()
		operations = []
		for stage, op_name, paint_field in STAGE_OPERATIONS:
			paint_item = self.get(paint_field)
			if not frappe.db.exists("Operation", op_name):
				frappe.get_doc({
					"doctype": "Operation",
					"name": op_name,
					"workstation": self.workstation or "Paint Booth",
					"painting_stage": stage,
					"default_paint_item": paint_item,
					"dry_time_hours": flt(self.dry_time_hours_per_coat),
				}).insert(ignore_permissions=True)
				log.append(f"created Operation: {op_name}")
			operations.append({
				"operation": op_name,
				"workstation": self.workstation or "Paint Booth",
				"time_in_mins": 10,
				"hour_rate": 0,
			})

		bom_items = [{
			"item_code": raw_item,
			"qty": 1,
			"uom": self.stock_uom,
			"stock_uom": self.stock_uom,
		}]
		for stage, op_name, paint_field in STAGE_OPERATIONS:
			paint_item = self.get(paint_field)
			if paint_item and flt(self.paint_qty_per_unit) > 0:
				bom_items.append({
					"item_code": paint_item,
					"qty": flt(self.paint_qty_per_unit),
					"uom": "Litre",
					"stock_uom": "Litre",
					"do_not_explode": 1,
				})

		bom = frappe.get_doc({
			"doctype": "BOM",
			"item": fg_item,
			"quantity": 1,
			"is_active": 1,
			"is_default": 1,
			"with_operations": 1,
			"company": company,
			"operations": operations,
			"items": bom_items,
		}).insert(ignore_permissions=True)
		bom.submit()
		log.append(f"created BOM: {bom.name}")
		return bom.name

	def _create_subcontracting_bom(self, fg_item, raw_item, service_item, log):
		company = self._item_defaults()
		doc = frappe.get_doc({
			"doctype": "Subcontracting BOM",
			"finished_good": fg_item,
			"finished_good_qty": 1,
			"finished_good_uom": self.stock_uom,
			"service_item": service_item,
			"service_item_qty": 1,
			"service_item_uom": self.uom,
			"service_item_rate": flt(self.base_rate),
			"is_active": 1,
			"company": company,
			"supplied_items": [{
				"rm_item_code": raw_item,
				"qty": 1,
				"stock_uom": self.stock_uom,
			}],
		}).insert(ignore_permissions=True)
		log.append(f"created Subcontracting BOM: {doc.name}")
		return doc.name
