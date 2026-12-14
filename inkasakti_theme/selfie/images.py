"""Decode and check a selfie sent by the camera screen."""

import base64
import binascii
import hashlib
from io import BytesIO

import frappe

MAX_BYTES = 5 * 1024 * 1024
FORMATS = {"JPEG": "jpg", "PNG": "png"}


def decode(data: str, label: str = "swafoto") -> tuple[bytes, str]:
	"""Return (content, extension) of a base64 or data-URL JPEG/PNG, or throw. `label` names the photo in messages."""
	_ = frappe._
	data = (data or "").strip()
	if data.startswith("data:") and "," in data:
		data = data.split(",", 1)[1]
	if not data:
		frappe.throw(_("Foto {0} kosong.").format(label))
	try:
		content = base64.b64decode(data, validate=True)
	except (binascii.Error, ValueError):
		frappe.throw(_("Foto {0} tidak valid.").format(label))
	if len(content) > MAX_BYTES:
		frappe.throw(_("Ukuran foto {0} harus di bawah 5 MB.").format(label))
	try:
		from PIL import Image

		image = Image.open(BytesIO(content))
		image.verify()
		fmt = image.format
	except Exception:
		frappe.throw(_("Foto {0} bukan gambar yang valid.").format(label))
	if fmt not in FORMATS:
		frappe.throw(_("Foto {0} harus berformat JPEG atau PNG.").format(label))
	return content, FORMATS[fmt]


def sha256(content: bytes) -> str:
	return hashlib.sha256(content).hexdigest()
