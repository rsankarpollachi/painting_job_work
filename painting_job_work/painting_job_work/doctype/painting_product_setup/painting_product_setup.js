frappe.ui.form.on("Painting Product Setup", {
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.status === "Completed") {
			const parts = [];
			if (frm.doc.raw_item) parts.push(`<a href="/app/item/${encodeURIComponent(frm.doc.raw_item)}">${frm.doc.raw_item}</a>`);
			if (frm.doc.fg_item) parts.push(`<a href="/app/item/${encodeURIComponent(frm.doc.fg_item)}">${frm.doc.fg_item}</a>`);
			if (frm.doc.service_item) parts.push(`<a href="/app/item/${encodeURIComponent(frm.doc.service_item)}">${frm.doc.service_item}</a>`);
			if (frm.doc.bom) parts.push(`<a href="/app/bom/${encodeURIComponent(frm.doc.bom)}">${frm.doc.bom}</a>`);
			if (frm.doc.subcontracting_bom) parts.push(`<a href="/app/subcontracting-bom/${encodeURIComponent(frm.doc.subcontracting_bom)}">${frm.doc.subcontracting_bom}</a>`);
			frm.dashboard.set_headline(`Created: ${parts.join(" · ")}`);
		}
		if (frm.doc.docstatus === 2 && frm.doc.status === "Reverted") {
			frm.dashboard.set_headline(
				__("Reverted — all Items / BOM / Subcontracting BOM created by this setup have been deleted.")
			);
		}
	},
	product_label(frm) {
		if (!frm.doc.product_label) return;
		const slug = frm.doc.product_label.toUpperCase().replace(/[^A-Z0-9]+/g, "-").replace(/^-+|-+$/g, "");
		if (!frm.doc.raw_item_code) frm.set_value("raw_item_code", `${slug}-RAW`);
		if (!frm.doc.fg_item_code) frm.set_value("fg_item_code", `${slug}-PAINTED`);
		if (!frm.doc.service_item_code) frm.set_value("service_item_code", `${slug}-PAINT-SVC`);
	}
});
