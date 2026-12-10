"""Pure installment math for Kasbon. No Frappe import, so it is tested without a site."""

import calendar
import datetime as dt

MAX_INSTALLMENTS = 36


def split(amount, installments):
	"""Equal whole-rupiah installments; the last one takes the remainder so the sum is exact."""
	amount, installments = int(round(amount)), int(installments)
	if amount <= 0:
		raise ValueError("Jumlah kasbon harus lebih dari 0.")
	if not 1 <= installments <= MAX_INSTALLMENTS:
		raise ValueError(f"Jumlah cicilan harus 1 sampai {MAX_INSTALLMENTS} kali.")
	each = amount // installments
	if each == 0:
		raise ValueError("Cicilan terlalu kecil untuk jumlah kasbon ini.")
	return [each] * (installments - 1) + [amount - each * (installments - 1)]


def add_months(day, months):
	"""Same day `months` later, clamped to the month's last day (31 Jan + 1 = 28/29 Feb)."""
	y, m = divmod(day.month - 1 + months, 12)
	year, month = day.year + y, m + 1
	return dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def build(amount, installments, first_date):
	"""Rows of {due_date, amount}, one per month from first_date."""
	return [{"due_date": add_months(first_date, i), "amount": a} for i, a in enumerate(split(amount, installments))]
