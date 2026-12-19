"""Rumus harga custom sofa/dipan, murni tanpa frappe. Nominal tarif datang dari Item Price/settings, bukan dari sini."""

from dataclasses import dataclass

from inkasakti_theme.pos_payment.fees import round_half_even

LACI_KULIT_BAHAN = frozenset({"KULIT-AUSTIN", "KULIT-HUMMER"})


class RuleError(ValueError):
	"""Input custom tidak valid; pesan untuk kasir, berbahasa Indonesia."""


@dataclass(frozen=True)
class Line:
	label: str
	amount: float


@dataclass(frozen=True)
class Quote:
	unit_total: float
	lines: tuple
	base_size: int | None = None


def _rp(value) -> float:
	return round_half_even(value, 0)


def _count(value, label: str, minimum: int = 0) -> int:
	if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
		raise RuleError(f"{label} harus bilangan bulat minimal {minimum}.")
	return value


def sofa_quote(per_seat: float, sets: list, tunggal: int, tunggal_fee: float) -> Quote:
	tunggal = _count(tunggal, "Dudukan tunggal")
	if not sets and tunggal == 0:
		raise RuleError("Isi minimal satu set sofa atau satu dudukan tunggal.")
	seats = tunggal
	for one in sets:
		if not one:
			raise RuleError("Set sofa tidak boleh kosong.")
		seats += sum(_count(n, "Jumlah dudukan per bagian", 1) for n in one)
	lines = [Line(f"Sofa {seats} dudukan", _rp(per_seat * seats))]
	if tunggal:
		lines.append(Line(f"Dudukan tunggal × {tunggal}", _rp(tunggal_fee * tunggal)))
	return Quote(_rp(sum(l.amount for l in lines)), tuple(lines))


def aksesori_quote(price: float, label: str = "Aksesori") -> Quote:
	amount = _rp(price)
	return Quote(amount, (Line(label, amount),))


def size_base(width: float, sizes: list) -> tuple:
	"""(ukuran_acuan, faktor): ukuran baku terkecil >= lebar; di atas terbesar, prorata."""
	try:
		width = float(width)
	except (TypeError, ValueError):
		raise RuleError("Lebar harus berupa angka.") from None
	if not width > 0 or width == float("inf"):
		raise RuleError("Lebar harus lebih dari 0.")
	if not sizes:
		raise RuleError("Daftar ukuran baku kosong.")
	sizes = sorted(int(s) for s in sizes)
	for size in sizes:
		if size >= width:
			return size, 1.0
	return sizes[-1], width / sizes[-1]


def dipan_quote(
	prices_by_size: dict,
	width: float,
	laci: int = 0,
	laci_price: float = 0,
	kolam_price: float | None = None,
	bongkar_pasang_by_size: dict | None = None,
) -> Quote:
	laci = _count(laci, "Jumlah laci")
	prices = {int(k): v for k, v in prices_by_size.items()}
	base, factor = size_base(width, list(prices))
	width_label = f"{width:g}" if isinstance(width, (int, float)) else str(width)
	lines = [Line(f"Dipan lebar {width_label} cm (acuan {base})", _rp(prices[base] * factor))]
	if laci:
		lines.append(Line(f"Laci × {laci}", _rp(laci * laci_price)))
	if kolam_price is not None:
		lines.append(Line("Kolam", _rp(kolam_price)))
	if bongkar_pasang_by_size is not None:
		bp = {int(k): v for k, v in bongkar_pasang_by_size.items()}
		bp_base, _ = size_base(width, list(bp))
		lines.append(Line(f"Bongkar pasang ({bp_base})", _rp(bp[bp_base])))
	return Quote(_rp(sum(l.amount for l in lines)), tuple(lines), base)


def size_quote(prices_by_size: dict, width: float, label: str, prorata: bool = True, extras: tuple = ()) -> Quote:
	"""Harga per ukuran baku (kunci = semua ukuran baku, nilai None = tanpa harga); extras apa adanya."""
	prices = {int(k): v for k, v in prices_by_size.items()}
	base, factor = size_base(width, list(prices))
	if factor > 1 and not prorata:
		raise RuleError(f"{label} maksimal {base} cm.")
	if prices[base] is None:
		raise RuleError(f"{label} tidak tersedia untuk ukuran {base}.")
	lines = [Line(f"{label} lebar {float(width):g} cm (acuan {base})", _rp(prices[base] * factor))]
	lines += [Line(name, _rp(amount)) for name, amount in extras]
	return Quote(_rp(sum(l.amount for l in lines)), tuple(lines), base)


def check_laci_kulit(laci: int, bahan_grup: str, bahan_code: str) -> None:
	if laci and bahan_grup == "Kulit" and bahan_code not in LACI_KULIT_BAHAN:
		raise RuleError("Laci pada bahan kulit hanya tersedia untuk Austin dan Hummer.")


def cancellation_split(dp: float, penyebab: str, refund_pelanggan_persen: float, refund_perusahaan_persen: float) -> tuple:
	"""(refund, fee) dari DP menurut penyebab pembatalan."""
	persen = {"Pelanggan": refund_pelanggan_persen, "Perusahaan": refund_perusahaan_persen}.get(penyebab)
	if persen is None:
		raise RuleError("Penyebab pembatalan harus Pelanggan atau Perusahaan.")
	refund = _rp(dp * persen / 100)
	return refund, _rp(dp - refund)
