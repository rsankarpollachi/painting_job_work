frappe.ui.form.on("Painting Customer Onboarding", {
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.status === "Completed") {
			frm.dashboard.set_headline(
				`Created <a href="/app/customer/${encodeURIComponent(frm.doc.customer)}">${frm.doc.customer}</a>`
				+ (frm.doc.customer_warehouse ? ` · <a href="/app/warehouse/${encodeURIComponent(frm.doc.customer_warehouse)}">${frm.doc.customer_warehouse}</a>` : "")
				+ (frm.doc.contact ? ` · <a href="/app/contact/${encodeURIComponent(frm.doc.contact)}">Contact</a>` : "")
				+ (frm.doc.address ? ` · <a href="/app/address/${encodeURIComponent(frm.doc.address)}">Address</a>` : "")
			);
		}
		if (frm.doc.docstatus === 2 && frm.doc.status === "Reverted") {
			frm.dashboard.set_headline(
				__("Reverted — the Customer / Warehouse / Contact / Address records created by this onboarding have been deleted.")
			);
		}
	}
});
