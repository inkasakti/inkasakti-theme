from frappe.model.document import Document

from inkasakti_theme.pesanan import settings


class InkasaktiPesananSettings(Document):
	def validate(self):
		self.update(settings.bersihkan({field: self.get(field) for field in settings.PEMBERSIH}))
