import unittest
from unittest.mock import patch
from types import SimpleNamespace

from tests.helpers import load_app_module
from tests import frappe_stub


class PickupTests(unittest.TestCase):
    def setUp(self):
        frappe_stub.install()
        self.delivery = load_app_module("pos_delivery")
        self.cashier_field = None
        self.delivery.frappe.get_meta = lambda doctype: SimpleNamespace(get_field=lambda name: self.cashier_field)

    def invoice(self, mode, **values):
        fields = dict(custom_ik_pos_fulfillment=mode, custom_ik_pos_recipient="Pelanggan",
                      custom_ik_pos_phone="081234", custom_ik_pos_address="")
        fields.update(values)
        return SimpleNamespace(is_pos=1, pos_profile="Pabrik", is_return=0, get=fields.get)

    def test_pickup_without_address(self):
        invoice = self.invoice("Ambil Sendiri", custom_ik_pos_address="alamat lama")
        self.delivery.validate_before_submit(invoice)
        self.assertEqual(invoice.custom_ik_pos_address, "")

    def test_required_contact(self):
        for mode in ("Ambil Sendiri", "Dikirim"):
            for key in ("custom_ik_pos_recipient", "custom_ik_pos_phone"):
                with self.subTest(mode=mode, field=key), patch.object(self.delivery.frappe, "throw", side_effect=ValueError), self.assertRaises(ValueError):
                    self.delivery.validate_before_submit(self.invoice(mode, **{key: " "}))

    def test_cashier_required_once_field_exists(self):
        self.cashier_field = SimpleNamespace(options="\nSilvia")
        with patch.object(self.delivery.frappe, "throw", side_effect=ValueError), self.assertRaises(ValueError):
            self.delivery.validate_before_submit(self.invoice("Ambil Sendiri"))
        self.delivery.validate_before_submit(self.invoice("Ambil Sendiri", custom_kasir_bertugas="Silvia"))

    def test_delivery_requires_address(self):
        with patch.object(self.delivery.frappe, "throw", side_effect=ValueError), self.assertRaises(ValueError):
            self.delivery.validate_before_submit(self.invoice("Dikirim"))
        self.delivery.validate_before_submit(self.invoice("Dikirim", custom_ik_pos_address="Jayapura"))
