import json

import frappe
from frappe import _
from frappe.query_builder.functions import Count, Sum
from frappe.utils import cint, flt, get_number_format_info, now, today

from easy_pos.api.currency import get_profile_currency, get_profile_currency_context


def get_currency_precision() -> int:
	"""Same resolution ERPNext itself uses (erpnext.accounts.utils.get_currency_precision):
	System Settings' explicit Currency Precision, else derived from the Number Format."""
	explicit = frappe.db.get_default("currency_precision")
	if explicit not in (None, ""):
		return cint(explicit)  # an explicit 0 (usual for IDR) means 0, not "unset"
	number_format = frappe.db.get_default("number_format") or "#,###.##"
	return get_number_format_info(number_format)[2]


def get_float_precision() -> int:
	return cint(frappe.db.get_default("float_precision")) or 3


@frappe.whitelist()
def get_precision_settings() -> dict:
	return {
		"currency_precision": get_currency_precision(),
		"float_precision": get_float_precision(),
	}


@frappe.whitelist(methods=["GET"])
def get_duty_cashiers() -> list[str]:
	"""Names for the Kasir Bertugas picker, kept in the Select options of the Sales Invoice custom field."""
	field = frappe.get_meta("Sales Invoice").get_field("custom_kasir_bertugas")
	return [name for name in (field.options or "").split("\n") if name] if field else []


@frappe.whitelist()
def check_opening_entry(user: str) -> dict:
	if user != frappe.session.user:
		frappe.throw(_("You can only open your own shift"), frappe.PermissionError)
	open_vouchers = frappe.get_all(
		"EP Opening Entry",
		filters={"user": user, "ep_closing_entry": ["in", ["", None]], "docstatus": 1},
		fields=["name"],
		order_by="period_start_date desc",
		limit=1,
	)

	if not open_vouchers:
		return {}
	doc = frappe.get_doc("EP Opening Entry", open_vouchers[0].get("name"))
	doc.check_permission("read")
	return doc.as_dict()


def _payments_by_mode(condition) -> list:
	"""Money kept per payment mode. A cash row holds what the customer handed over, so ERPNext takes the change off."""
	from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import get_payments

	SalesInvoice = frappe.qb.DocType("Sales Invoice")
	invoices = (
		frappe.qb.from_(SalesInvoice)
		.select(SalesInvoice.name, SalesInvoice.change_amount, SalesInvoice.account_for_change_amount)
		.where(condition)
	).run(as_dict=True)
	for invoice in invoices:
		invoice.doctype = "Sales Invoice"
	return get_payments(invoices)


def _settlements_by_mode(opening_entry: str) -> dict:
	"""Receivables collected during the shift (inkasakti_theme/pos_payment/settle.py), per payment mode."""
	if not frappe.get_meta("Payment Entry").get_field("custom_ep_opening_entry"):
		return {}
	totals = {}
	for entry in frappe.get_all(
		"Payment Entry",
		filters={"custom_ep_opening_entry": opening_entry, "docstatus": 1, "payment_type": "Receive"},
		fields=["mode_of_payment", "received_amount"],
	):
		totals[entry.mode_of_payment] = totals.get(entry.mode_of_payment, 0) + flt(entry.received_amount)
	return totals


@frappe.whitelist()
def get_closing_entry(opening_details: dict) -> dict:
	open_voucher = frappe.get_doc("EP Opening Entry", opening_details.get("name"))
	open_voucher.check_permission("read")  # the totals below are read straight from the tables
	pos_profile = frappe.get_doc("POS Profile", opening_details.get("pos_profile"))

	SalesInvoice = frappe.qb.DocType("Sales Invoice")
	payments = _payments_by_mode(
		(SalesInvoice.custom_ep_opening_entry == opening_details.get("name")) & (SalesInvoice.docstatus == 1)
	)

	closing_amount_dict = {payment.get("mode_of_payment"): payment.get("amount") for payment in payments}
	settlements = _settlements_by_mode(opening_details.get("name"))
	opening_amount_dict = {
		balance.get("mode_of_payment"): balance.get("opening_amount")
		for balance in open_voucher.get("balance_details")
	}

	closing_balance = []

	# Derived from the POS Profile's currently configured payment modes (not the
	# Opening Entry's snapshot) so newly added modes show up for an already-open shift.
	for payment_row in pos_profile.get("payments"):
		mode_of_payment = payment_row.get("mode_of_payment")
		opening_amount = opening_amount_dict.get(mode_of_payment, 0)
		settled = settlements.get(mode_of_payment, 0)
		closing_amount = flt(closing_amount_dict.get(mode_of_payment)) + settled
		closing_balance.append(
			{
				"mode_of_payment": mode_of_payment,
				"opening_amount": opening_amount,
				"closing_amount": closing_amount,
				"receivables_collected": settled,
				"automatically_calculated": cint(payment_row.get("ep_automatically_calculated", 1)),
			}
		)

	return {"details": closing_balance}


@frappe.whitelist()
def create_opening_entry(opening_details: dict) -> dict:
	opening_entry = (
		frappe.get_doc(
			{
				"doctype": "EP Opening Entry",
				"company": opening_details.get("company"),
				"pos_profile": opening_details.get("pos_profile"),
				"balance_details": opening_details.get("balance_details"),
				"period_start_date": now(),
				"posting_date": today(),
				"user": frappe.session.user,
			}
		)
		.insert()
		.submit()
	)

	return opening_entry.as_dict()


@frappe.whitelist()
def create_closing_entry(closing_details: dict) -> dict:
	closing_entry = (
		frappe.get_doc(
			{
				"doctype": "EP Closing Entry",
				"company": closing_details.get("company"),
				"pos_profile": closing_details.get("pos_profile"),
				"payment_reconciliation": closing_details.get("closing_details"),
				"period_start_date": closing_details.get("period_start_date"),
				"posting_date": today(),
				"posting_time": now(),
				"pos_opening_entry": closing_details.get("pos_opening_entry"),
				"user": frappe.session.user,
			}
		)
		.insert()
		.submit()
	)

	if closing_details.get("pos_opening_entry"):
		frappe.get_doc("EP Opening Entry", closing_details.get("pos_opening_entry")).check_permission("write")
		frappe.db.set_value(
			"EP Opening Entry",
			closing_details.get("pos_opening_entry"),
			"ep_closing_entry",
			closing_entry.name,
		)

	return closing_entry.as_dict()


@frappe.whitelist()
def get_taxes_and_charges_template(taxes_and_charges: str | None = None) -> list:
	"""Resolved order-level tax rows for a Sales Taxes and Charges Template —
	the same shape the terminal needs to preview taxes before the invoice is
	saved. POS invoices (is_pos=1) skip ERPNext's own auto-population of the
	`taxes` table from this template (see accounts_controller.set_taxes_and_charges,
	which early-returns when is_pos is set), so the terminal must build and pass
	the `taxes` rows itself on create_invoice, same as create_credit_note already
	does by copying the original invoice's taxes."""
	if not taxes_and_charges:
		return []
	doc = frappe.get_cached_doc("Sales Taxes and Charges Template", taxes_and_charges)
	return [
		{
			"charge_type": row.charge_type,
			"row_id": row.row_id,
			"account_head": row.account_head,
			"description": row.description,
			"cost_center": row.cost_center,
			"rate": row.rate,
			"tax_amount": row.tax_amount,
			"included_in_print_rate": row.included_in_print_rate,
		}
		for row in doc.taxes
	]


def _save_sales_invoice(invoice: dict, opening_details: dict, ep_offline_id: str | None = None):
	"""Builds/updates the Sales Invoice doc from cart payload + opening details and
	inserts/saves it (Draft, since callers decide separately whether to submit).

	ep_offline_id is only meaningful on the insert path (a new invoice being
	created from the POS Terminal's offline write queue, see
	easy_pos.api.sync.push_offline_invoice) — it stamps the client-generated
	UUID onto the doc so a retried push can find it instead of duplicating it."""
	# Same warehouse + price list the terminal fetched stock/rate from (see
	# easy_pos.api.item.get_items) so the invoice deducts stock from where it
	# was actually shown as available, completing the POS Profile-driven flow.
	pos_profile = frappe.get_cached_doc("POS Profile", opening_details.get("pos_profile"))

	currency_precision = get_currency_precision()

	# Set explicitly rather than left to ERPNext's own defaulting, so a profile
	# whose currency (or Price List currency) differs from the Company's posts
	# at the right exchange rate — the cart's rates are already in this
	# currency (see easy_pos.api.currency.get_rate_factors).
	currency_ctx = get_profile_currency_context(pos_profile.name)
	currency_fields = {
		"currency": currency_ctx.currency,
		"conversion_rate": currency_ctx.conversion_rate,
		"price_list_currency": currency_ctx.price_list_currency,
		"plc_conversion_rate": currency_ctx.plc_conversion_rate,
	}

	# Order-level ("additional") discount from the cart, mapped onto the Sales
	# Invoice's own discount fields so it flows through the standard
	# calculate_taxes_and_totals recalculation instead of being lost. Rounded
	# to the same precision the frontend used, so the stored value matches what
	# the cashier saw rather than drifting when Frappe re-rounds on save.
	additional_discount_percentage = flt(
		invoice.get("additional_discount_percentage"), precision=get_float_precision()
	)
	discount_fields = (
		{
			"additional_discount_percentage": additional_discount_percentage,
			"apply_discount_on": invoice.get("apply_discount_on") or "Grand Total",
		}
		if additional_discount_percentage
		else {
			"additional_discount_percentage": 0,
			"discount_amount": 0,
		}
	)

	items = invoice.get("items") or []
	for item in items:
		item["rate"] = flt(item.get("rate"), precision=currency_precision)
		item["amount"] = flt(item.get("amount"), precision=currency_precision)
		item["discount_amount"] = flt(item.get("discount_amount"), precision=currency_precision)
		# Pricing Rule outcome from easy_pos.api.pricing.get_cart_pricing, carried
		# through so the saved Sales Invoice Item records what actually discounted
		# it (desk's own POS/Sales Invoice persists the same fields).
		if item.get("price_list_rate") is not None:
			item["price_list_rate"] = flt(item.get("price_list_rate"), precision=currency_precision)
		if item.get("discount_percentage") is not None:
			item["discount_percentage"] = flt(item.get("discount_percentage"))

	payments = invoice.get("payments") or []
	for payment in payments:
		payment["amount"] = flt(payment.get("amount"), precision=currency_precision)

	# Order-level tax rows the terminal computed from the POS Profile's
	# taxes_and_charges template (see get_taxes_and_charges_template) — POS
	# invoices don't get these auto-populated server-side (is_pos short-circuits
	# accounts_controller.set_taxes_and_charges), so they must be passed in
	# explicitly, same as create_credit_note does for returns. tax_amount is
	# only a display hint from the frontend preview; calculate_taxes_and_totals
	# recomputes it for real from rate + item_tax_rate on save.
	taxes = []
	for tax in invoice.get("taxes") or []:
		taxes.append(
			{
				"charge_type": tax.get("charge_type"),
				"row_id": tax.get("row_id"),
				"account_head": tax.get("account_head"),
				"description": tax.get("description"),
				"cost_center": tax.get("cost_center"),
				"rate": flt(tax.get("rate")),
				"tax_amount": flt(tax.get("tax_amount"), precision=currency_precision),
				"included_in_print_rate": tax.get("included_in_print_rate"),
			}
		)
	tax_fields = {"taxes": taxes, "taxes_and_charges": pos_profile.taxes_and_charges}

	# Loyalty Program earn/redeem — ERPNext's own Sales Invoice.on_submit /
	# calculate_taxes_and_totals do the actual work (create the earned
	# Loyalty Point Entry, fold loyalty_amount into paid_amount) as long as
	# these fields are set going in; see erpnext.accounts.doctype.sales_invoice.
	# loyalty_program is set whenever the customer is enrolled (so points are
	# earned even when the cashier isn't redeeming this time); redemption only
	# applies when the cashier explicitly ticked it with a positive points value.
	redeeming = bool(invoice.get("redeem_loyalty_points")) and cint(invoice.get("loyalty_points")) > 0
	# ERPNext's loyalty code works in the invoice's currency with no conversion
	# (Loyalty Program.validate_loyalty_points, and SalesInvoice.make_gl_entries
	# posts loyalty_amount as if it were company currency), so redeeming on a
	# foreign-currency invoice would book the wrong amount. Block it outright.
	if redeeming and currency_ctx.currency != currency_ctx.company_currency:
		frappe.throw(
			_(
				"Loyalty points can't be redeemed on a {0} invoice. ERPNext only redeems them in the company's currency ({1})."
			).format(currency_ctx.currency, currency_ctx.company_currency)
		)
	loyalty_fields = {
		"loyalty_program": invoice.get("loyalty_program") or "",
		"redeem_loyalty_points": 1 if redeeming else 0,
		"loyalty_points": cint(invoice.get("loyalty_points")) if redeeming else 0,
	}

	# Pickup or delivery, plus the customer's Address to ship to. Name and phone come from the Customer itself
	# (inkasakti_theme.pos_delivery checks them on submit). Also the cashier's order note, and, on a partial
	# payment (POS Profile "Allow Partial Payment"), the date the rest is due.
	fulfillment = {
		field: invoice[field]
		for field in ("custom_ik_pos_fulfillment", "shipping_address_name", "remarks", "due_date", "custom_kasir_bertugas")
		if field in invoice
	}
	if invoice.get("sales_invoice"):
		sales_invoice = frappe.get_doc("Sales Invoice", invoice.get("sales_invoice"))
		sales_invoice.update(
			{
				"items": invoice.get("items"),
				"payments": invoice.get("payments"),
				"update_stock": 1,
				"set_warehouse": pos_profile.warehouse,
				"selling_price_list": pos_profile.selling_price_list,
				**fulfillment,
				**currency_fields,
				**discount_fields,
				**tax_fields,
				**loyalty_fields,
			}
		)
		sales_invoice.save()
	else:
		sales_invoice = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"customer": invoice.get("customer"),
				"items": invoice.get("items"),
				"pos_profile": opening_details.get("pos_profile"),
				"custom_ep_opening_entry": opening_details.get("name"),
				"is_pos": 1,
				"payments": invoice.get("payments"),
				"update_stock": 1,
				"set_warehouse": pos_profile.warehouse,
				"selling_price_list": pos_profile.selling_price_list,
				"ep_offline_id": ep_offline_id,
				**fulfillment,
				**currency_fields,
				**discount_fields,
				**tax_fields,
				**loyalty_fields,
			}
		)
		sales_invoice.insert()

	return sales_invoice, pos_profile


def _check_price_lock(sales_invoice, pos_profile, coupon_code: str | None = None) -> None:
	"""The POS Profile's "Allow User to Edit Rate" and "Allow User to Edit Discount", enforced on the server: the
	terminal only hides those fields, and the invoice rates come from the browser.

	shortcut: an offline sale is checked against today's prices when it syncs, so a price raised mid-shift rejects it;
	move the check to the price the terminal cached if that happens."""
	if not pos_profile.allow_discount_change and (
		flt(sales_invoice.additional_discount_percentage) or flt(sales_invoice.discount_amount)
	):
		frappe.throw(_("This POS Profile does not allow an invoice discount"), frappe.PermissionError)
	lines = [row for row in sales_invoice.items if not row.is_free_item]
	if pos_profile.allow_rate_change or not lines:
		return

	from easy_pos.api.pricing import get_cart_pricing

	expected = get_cart_pricing(
		[{"item_code": row.item_code, "qty": row.qty} for row in lines],
		pos_profile.name,
		sales_invoice.customer,
		coupon_code,
	)["items"]
	tolerance = 10 ** -get_currency_precision()
	for row, server in zip(lines, expected):
		if flt(row.rate) < flt(server["rate"]) - tolerance:
			frappe.throw(
				_("Row {0}: the price of {1} cannot be lowered on this POS Profile").format(row.idx, row.item_code),
				frappe.PermissionError,
			)


def _finalize_invoice(sales_invoice, pos_profile, coupon_code: str | None = None) -> None:
	"""Submit + coupon redemption + receipt notifications, the tail end of create_invoice(submit=True)."""
	_check_price_lock(sales_invoice, pos_profile, coupon_code)
	sales_invoice.submit()
	if coupon_code:
		from erpnext.accounts.doctype.pricing_rule.utils import update_coupon_code_count

		from easy_pos.api.pricing import _coupon_code_name

		coupon_name = _coupon_code_name(coupon_code)
		if coupon_name:
			update_coupon_code_count(coupon_name, "used")

	send_receipt_notifications(sales_invoice, pos_profile)


@frappe.whitelist()
def create_invoice(
	invoice: dict, opening_details: dict, submit: bool, coupon_code: str | None = None
) -> dict:
	sales_invoice, pos_profile = _save_sales_invoice(invoice, opening_details)

	if submit:
		_finalize_invoice(sales_invoice, pos_profile, coupon_code)

	return sales_invoice.as_dict()


def send_receipt_notifications(sales_invoice, pos_profile) -> None:
	# Notification.send() resolves recipients from its own `recipients` child
	# table and already logs/swallows per-channel failures internally.
	for fieldname in ("ep_email_notification", "ep_sms_notification"):
		notification_name = pos_profile.get(fieldname)
		if not notification_name:
			continue
		try:
			notification = frappe.get_cached_doc("Notification", notification_name)
			if notification.enabled:
				notification.send(sales_invoice)
		except Exception:
			frappe.log_error(
				title="POS receipt notification failed",
				message=frappe.get_traceback(),
			)


@frappe.whitelist()
def cancel_sales_invoice(name: str) -> dict:
	sales_invoice = frappe.get_doc("Sales Invoice", name)
	sales_invoice.cancel()
	return sales_invoice.as_dict()


def _return_taxes(original, taxes: list | None, currency_precision: int) -> list:
	"""Tax rows for a credit note. Inkasakti payment-method fees (rows marked custom_ik_biaya_metode on the
	original) are not refunded: they already went to the bank's admin charges."""
	fee_rows = {
		(row.get("account_head"), row.get("description"))
		for row in original.get("taxes") or []
		if row.get("custom_ik_biaya_metode")
	}
	return_taxes = []
	for tax in taxes or []:
		if (tax.get("account_head"), tax.get("description")) in fee_rows:
			continue
		return_taxes.append(
			{
				"charge_type": tax.get("charge_type"),
				"account_head": tax.get("account_head"),
				"description": tax.get("description"),
				"cost_center": tax.get("cost_center"),
				"rate": flt(tax.get("rate")),
				"tax_amount": flt(tax.get("tax_amount"), precision=currency_precision),
			}
		)
	return return_taxes


@frappe.whitelist()
def create_credit_note(name: str, items: list, taxes: list | None = None) -> dict:
	original = frappe.get_doc("Sales Invoice", name)

	if original.docstatus != 1:
		frappe.throw(_("Only a submitted invoice can be returned"))
	if original.is_return:
		frappe.throw(_("Cannot create a credit note against a credit note"))

	currency_precision = get_currency_precision()

	return_items = []
	for item in items or []:
		qty = flt(item.get("qty"))
		if not qty:
			continue
		return_items.append(
			{
				"item_code": item.get("item_code"),
				"item_name": item.get("item_name"),
				"uom": item.get("uom"),
				"rate": flt(item.get("rate"), precision=currency_precision),
				"qty": -abs(qty),
				"warehouse": item.get("warehouse") or original.set_warehouse,
				"income_account": item.get("income_account"),
				"cost_center": item.get("cost_center"),
			}
		)

	if not return_items:
		frappe.throw(_("Select at least one item to return"))

	# charge_type "Actual" uses tax_amount directly; percentage-based charge
	# types (On Net Total, On Previous Row Amount, ...) recompute tax_amount
	# from rate against the return's own (negative) net total — both fields
	# are passed through so either editable column takes effect correctly.
	return_taxes = _return_taxes(original, taxes, currency_precision)

	# The refund leaves the drawer of the shift that is open now, so the return counts there, not in the
	# original sale's shift (often closed already). No open shift: keep the original one, as before.
	open_shift = frappe.db.get_value(
		"EP Opening Entry",
		{"user": frappe.session.user, "ep_closing_entry": ["in", ["", None]], "docstatus": 1},
		"name",
		order_by="period_start_date desc",
	)

	credit_note = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"customer": original.customer,
			"company": original.company,
			"is_return": 1,
			"return_against": name,
			"selling_price_list": original.selling_price_list,
			"currency": original.currency,
			# A return must reverse at the original sale's rate, not today's.
			"conversion_rate": original.conversion_rate,
			"price_list_currency": original.price_list_currency,
			"plc_conversion_rate": original.plc_conversion_rate,
			"set_warehouse": original.set_warehouse,
			"update_stock": 1,
			"items": return_items,
			"taxes": return_taxes,
			"taxes_and_charges": original.taxes_and_charges,
			# Mirrors the original invoice's POS context so the credit note shows
			# up in the Invoices list view (fetchInvoices filters on is_pos=1) and
			# stays scoped to the same shift for closing calculations — a return
			# with is_pos unset silently disappeared from the list page.
			"is_pos": original.is_pos,
			"pos_profile": original.pos_profile,
			"custom_ep_opening_entry": open_shift or original.custom_ep_opening_entry,
		}
	)
	credit_note.insert()
	credit_note.submit()

	return credit_note.as_dict()


def _hour_of(posting_time) -> int:
	"""Sales Invoice.posting_time comes back as a timedelta via frappe.qb, or a
	'HH:MM:SS' string via frappe.get_all — normalize both to an hour bucket."""
	if isinstance(posting_time, str):
		return int(posting_time.split(":")[0]) if posting_time else 0
	if hasattr(posting_time, "seconds"):
		return int(posting_time.seconds // 3600)
	return 0


@frappe.whitelist()
def get_past_shifts(limit: int = 30) -> list:
	"""Closed EP Opening Entry records for the logged-in cashier, most recent first —
	powers the Reports page's shift picker so a cashier can review a past shift's
	summary (get_sales_report's 'shift' scope already accepts any opening_entry,
	not just the currently open one)."""
	return frappe.get_all(
		"EP Opening Entry",
		filters={
			"user": frappe.session.user,
			"docstatus": 1,
			"ep_closing_entry": ["not in", ["", None]],
		},
		fields=["name", "pos_profile", "period_start_date"],
		order_by="period_start_date desc",
		limit_page_length=cint(limit),
	)


@frappe.whitelist()
def get_sales_report(
	scope: str,
	opening_entry: str | None = None,
	pos_profile: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	currency: str | None = None,
) -> dict:
	"""Cashier-scoped reports/dashboard data. `scope` is 'shift' (all invoices under
	the given opening entry), or 'today'/'range' (the logged-in cashier's own invoices,
	optionally narrowed to a POS Profile, over from_date..to_date).

	Totals are only ever summed within one currency: 'today'/'range' are filtered to
	`currency` (else the profile's, else the most-used one), and the response lists
	every currency the cashier sold in for that period so the page can switch."""
	SalesInvoice = frappe.qb.DocType("Sales Invoice")
	SalesInvoiceItem = frappe.qb.DocType("Sales Invoice Item")

	condition = (SalesInvoice.docstatus == 1) & (SalesInvoice.is_pos == 1)

	if scope == "shift":
		if not opening_entry:
			frappe.throw(_("opening_entry is required for shift scope"))
		frappe.get_doc("EP Opening Entry", opening_entry).check_permission("read")
		condition &= SalesInvoice.custom_ep_opening_entry == opening_entry
	else:
		condition &= SalesInvoice.owner == frappe.session.user
		if pos_profile:
			condition &= SalesInvoice.pos_profile == pos_profile
		if from_date and to_date:
			condition &= (SalesInvoice.posting_date >= from_date) & (SalesInvoice.posting_date <= to_date)

	available_currencies = [
		row.currency
		for row in (
			frappe.qb.from_(SalesInvoice)
			.select(SalesInvoice.currency, Count(SalesInvoice.name).as_("invoice_count"))
			.where(condition)
			.groupby(SalesInvoice.currency)
			.orderby(Count(SalesInvoice.name), order=frappe.qb.desc)
		).run(as_dict=True)
		if row.currency
	]
	if scope == "shift":
		report_currency = get_profile_currency(
			frappe.db.get_value("EP Opening Entry", opening_entry, "pos_profile")
		)
	elif currency in available_currencies:
		report_currency = currency
	elif pos_profile and get_profile_currency(pos_profile) in available_currencies:
		report_currency = get_profile_currency(pos_profile)
	elif available_currencies:
		report_currency = available_currencies[0]
	else:
		report_currency = currency or (get_profile_currency(pos_profile) if pos_profile else None)
	if scope != "shift" and report_currency:
		condition &= SalesInvoice.currency == report_currency

	invoices = (
		frappe.qb.from_(SalesInvoice)
		.select(
			SalesInvoice.name,
			SalesInvoice.grand_total,
			SalesInvoice.is_return,
			SalesInvoice.discount_amount,
			SalesInvoice.posting_date,
			SalesInvoice.posting_time,
			SalesInvoice.customer_name,
		)
		.where(condition)
	).run(as_dict=True)

	sales = [inv for inv in invoices if not cint(inv.is_return)]
	returns = [inv for inv in invoices if cint(inv.is_return)]

	gross_sales = sum(flt(inv.grand_total) for inv in sales)
	returns_amount = sum(abs(flt(inv.grand_total)) for inv in returns)
	discount_amount = sum(flt(inv.discount_amount) for inv in sales)
	transaction_count = len(sales)

	trend_bucket = {}
	group_by_hour = scope in ("shift", "today")
	for inv in sales:
		key = _hour_of(inv.posting_time) if group_by_hour else str(inv.posting_date)
		trend_bucket[key] = trend_bucket.get(key, 0) + flt(inv.grand_total)

	if group_by_hour:
		sales_trend = [
			{"label": f"{hour:02d}:00", "amount": trend_bucket.get(hour, 0)}
			for hour in sorted(trend_bucket.keys())
		]
	else:
		sales_trend = [{"label": key, "amount": amount} for key, amount in sorted(trend_bucket.items())]

	payments = _payments_by_mode(condition)

	top_items = (
		frappe.qb.from_(SalesInvoice)
		.join(SalesInvoiceItem)
		.on(SalesInvoiceItem.parent == SalesInvoice.name)
		.select(
			SalesInvoiceItem.item_code,
			SalesInvoiceItem.item_name,
			Sum(SalesInvoiceItem.qty).as_("qty"),
			Sum(SalesInvoiceItem.amount).as_("amount"),
		)
		.where(condition)
		.groupby(SalesInvoiceItem.item_code, SalesInvoiceItem.item_name)
		.orderby(Sum(SalesInvoiceItem.amount), order=frappe.qb.desc)
		.limit(8)
	).run(as_dict=True)

	shift_summary = None
	if scope == "shift":
		open_voucher = frappe.get_doc("EP Opening Entry", opening_entry)
		shift_summary = get_closing_entry({"name": opening_entry, "pos_profile": open_voucher.pos_profile})

	recent_invoices = sorted(
		invoices, key=lambda inv: (str(inv.posting_date), str(inv.posting_time)), reverse=True
	)[:8]

	return {
		"kpis": {
			"gross_sales": gross_sales,
			"net_sales": gross_sales - returns_amount - discount_amount,
			"transaction_count": transaction_count,
			"avg_ticket": (gross_sales / transaction_count) if transaction_count else 0,
		},
		"payment_breakdown": payments,
		"sales_trend": sales_trend,
		"top_items": top_items,
		"discounts": {
			"discount_amount": discount_amount,
			"discount_count": len([inv for inv in sales if flt(inv.discount_amount) > 0]),
			"return_amount": returns_amount,
			"return_count": len(returns),
		},
		"shift_summary": shift_summary,
		"recent_invoices": recent_invoices,
		# Every amount above is in this one currency (the invoices' own transaction
		# currency); available_currencies lets the page switch when the cashier
		# sold in more than one over the period.
		"currency": report_currency,
		"available_currencies": available_currencies,
	}
