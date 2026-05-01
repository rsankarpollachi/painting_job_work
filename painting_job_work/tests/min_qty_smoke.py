"""Smoke test for Painting Settings min-qty enforcement and default T&Cs.

Run: bench --site painting.localhost execute painting_job_work.tests.min_qty_smoke.run
"""

import frappe


def run():
	results = []
	settings = frappe.get_doc("Painting Settings")
	original = {
		"enforce_min_qty": settings.enforce_min_qty,
		"default_min_painting_qty": settings.default_min_painting_qty,
		"default_terms_html": settings.default_terms_html,
	}

	customer = frappe.db.get_value("Customer", {"customer_name": "Green Pine Makers"}, "name") or "Green Pine Makers"
	item = "STOOL-PAINTED-GP"
	original_min = frappe.db.get_value("Item", item, "min_painting_qty")
	frappe.db.set_value("Item", item, "min_painting_qty", 5)

	def make_qtn(qty):
		q = frappe.get_doc({
			"doctype": "Quotation",
			"quotation_to": "Customer",
			"party_name": customer,
			"items": [{"item_code": item, "qty": qty, "rate": 100}],
		})
		return q

	try:
		# Toggle OFF — low qty should pass
		settings.enforce_min_qty = 0
		settings.default_terms_html = "<p>Default painting T&Cs (test).</p>"
		settings.save(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_document_cache("Painting Settings", "Painting Settings")
		frappe.clear_cache(doctype="Painting Settings")

		q1 = make_qtn(qty=2)
		q1.insert(ignore_permissions=True)
		results.append(("toggle_off_low_qty", "PASS", f"Quotation {q1.name} saved with qty=2 (below min=5)"))
		assert q1.terms and "Default painting" in q1.terms, f"T&Cs not auto-filled: {q1.terms!r}"
		results.append(("default_tc_autofill", "PASS", "T&Cs pre-filled from settings"))

		# Toggle ON, qty below min — should throw
		settings.enforce_min_qty = 1
		settings.save(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_document_cache("Painting Settings", "Painting Settings")
		frappe.clear_cache(doctype="Painting Settings")

		q2 = make_qtn(qty=2)
		try:
			q2.insert(ignore_permissions=True)
			results.append(("toggle_on_low_qty", "FAIL", "expected throw, got save"))
		except frappe.ValidationError as e:
			msg = str(e)
			if "Minimum painting qty" in msg:
				results.append(("toggle_on_low_qty", "PASS", "blocked with min-qty error"))
			else:
				results.append(("toggle_on_low_qty", "FAIL", f"unexpected error: {msg[:120]}"))

		# Toggle ON, qty above min — should pass
		q3 = make_qtn(qty=10)
		q3.insert(ignore_permissions=True)
		results.append(("toggle_on_meets_min", "PASS", f"Quotation {q3.name} saved with qty=10 (>= 5)"))

	finally:
		# Restore
		s = frappe.get_doc("Painting Settings")
		for k, v in original.items():
			setattr(s, k, v)
		s.save(ignore_permissions=True)
		frappe.db.set_value("Item", item, "min_painting_qty", original_min)
		frappe.db.commit()

	for step, status, detail in results:
		print(f"{status}  {step}  -> {detail}")
	failed = [r for r in results if r[1] != "PASS"]
	if failed:
		raise SystemExit(1)
	return results
