// Employee Checkin form: location status indicator plus Approve/Reject for check-ins outside the office radius.
// The server (inkasakti_theme.selfie.approval.review) re-checks every permission; this only decides what to show.
(function () {
	const METHOD = "inkasakti_theme.selfie.approval.review";
	const PENDING = "Menunggu persetujuan";
	const COLOURS = { "Di area kantor": "green", Disetujui: "green", [PENDING]: "orange", Ditolak: "red" };
	const REVIEWER_ROLES = ["HR Manager", "HR User", "System Manager"]; // = HR_ROLES in selfie/approval.py

	const indicator = (status) => (status && COLOURS[status] ? [status, COLOURS[status]] : null);

	function mayReview(doc, who) {
		if (!doc || doc.ik_location_status !== PENDING) return false;
		if (who.user === "Administrator" || who.user === doc.ik_approver) return true;
		return (who.roles || []).some((r) => REVIEWER_ROLES.includes(r));
	}

	function decide(frm, decision) {
		frappe.call({
			method: METHOD,
			args: { name: frm.doc.name, decision },
			freeze: true,
			callback: () => frm.reload_doc(),
		});
	}

	function refresh(frm) {
		const ind = indicator(frm.doc.ik_location_status);
		if (ind) frm.page.set_indicator(__(ind[0]), ind[1]);
		if (!mayReview(frm.doc, { user: frappe.session.user, roles: frappe.user_roles })) return;
		frm.add_custom_button(__("Setujui"), () => decide(frm, "approve")).addClass("btn-primary");
		frm.add_custom_button(__("Tolak"), () =>
			frappe.confirm(__("Tolak absen ini? Absen tidak akan dihitung hadir."), () => decide(frm, "reject"))
		);
	}

	window.ik_checkin_form = { METHOD, indicator, mayReview };
	if (typeof frappe !== "undefined" && frappe.ui && frappe.ui.form) {
		frappe.ui.form.on("Employee Checkin", { refresh });
	}
})();
