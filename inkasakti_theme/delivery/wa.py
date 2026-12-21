"""Tautan WhatsApp untuk nomor ponsel Indonesia."""

import re
from urllib.parse import quote


def normalize_id_phone(raw: str | None) -> str:
	number = re.sub(r"[\s().-]", "", raw or "")
	match = re.fullmatch(r"(?:0|\+?62)(8[0-9]{8,11})", number)
	return "62" + match.group(1) if match else ""


def build_wa_url(phone: str | None, template: str, *, customer: str, nota: str, alamat: str, sisa: float) -> str:
	number = normalize_id_phone(phone)
	if not number:
		return ""
	amount = f"Rp{sisa:,.0f}".replace(",", ".") if sisa > 0 else ""
	values = {
		"customer": customer,
		"nota": nota,
		"alamat": alamat,
		"sisa": amount,
		"sisa_info": f" Sisa tagihan {amount}." if amount else "",
	}
	message = re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], m[0]), template)
	return f"https://wa.me/{number}?text={quote(message, safe='')}"
