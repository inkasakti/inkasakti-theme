"""Biaya per metode bayar terminal POS. Tanpa frappe, supaya rumus yang sama mudah diuji dan disamakan dengan terminal."""

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal


@dataclass(frozen=True)
class Rule:
	mode_of_payment: str
	wajib_foto: bool
	biaya_persen: float
	minimal_total: float
	keterangan: str = ""


@dataclass(frozen=True)
class FeeLine:
	mode_of_payment: str
	porsi: float
	biaya: float
	description: str


def round_half_even(value, precision: int) -> float:
	"""Pembulatan banker's, sama dengan bawaan Frappe dan dengan terminal."""
	return float(Decimal(str(value)).quantize(Decimal(1).scaleb(-int(precision)), rounding=ROUND_HALF_EVEN))


def _percent(value) -> str:
	return format(Decimal(str(value)).normalize(), "f")


def describe(rule: Rule) -> str:
	return (rule.keterangan or "").strip() or f"Biaya layanan {rule.mode_of_payment} {_percent(rule.biaya_persen)}%"


def applies(rule: Rule | None, total_belanja: float) -> bool:
	if not rule or (rule.biaya_persen or 0) <= 0:
		return False
	return not rule.minimal_total or total_belanja > rule.minimal_total


def porsi_of(payment: dict) -> float:
	porsi = payment.get("custom_ik_porsi")
	return float(porsi if porsi not in (None, "") else payment.get("amount") or 0)


def compute_fees(total_belanja: float, payments: list, rules: dict, precision: int) -> list:
	lines = []
	for payment in payments or []:
		rule = rules.get(payment.get("mode_of_payment"))
		porsi = porsi_of(payment)
		if porsi <= 0 or not applies(rule, total_belanja):
			continue
		biaya = round_half_even(porsi * rule.biaya_persen / 100, precision)
		if biaya > 0:
			lines.append(FeeLine(rule.mode_of_payment, porsi, biaya, describe(rule)))
	return lines
