import unittest
from unittest.mock import patch
from types import SimpleNamespace

from tests.helpers import load_app_module
from tests import frappe_stub


class FakeDb:
    def __init__(self, mobile="081234", walk_in="Pelanggan Umum", links=(("ADDR-1", "Budi"),)):
        self.mobile, self.walk_in, self.links = mobile, walk_in, set(links)

    def get_value(self, doctype, name, field):
        return {"POS Profile": self.walk_in, "Customer": self.mobile}[doctype]

    def exists(self, doctype, filters):
        return (filters["parent"], filters["link_name"]) in self.links


class FulfillmentTests(unittest.TestCase):
    def setUp(self):
        frappe_stub.install()
        self.delivery = load_app_module("pos_delivery")
        self.cashier_field = None
        self.delivery.frappe.get_meta = lambda doctype: SimpleNamespace(get_field=lambda name: self.cashier_field)

    def invoice(self, mode, **values):
        fields = dict(custom_ik_pos_fulfillment=mode, customer="Budi", shipping_address_name="", customer_address="")
        fields.update(values)
        return SimpleNamespace(is_pos=1, pos_profile="Pabrik", is_return=0, get=fields.get)

    def check(self, invoice, db=None):
        with patch.object(self.delivery.frappe, "db", db or FakeDb(), create=True):
            self.delivery.validate_before_submit(invoice)

    def assertRejected(self, invoice, db=None):
        with patch.object(self.delivery.frappe, "throw", side_effect=ValueError), self.assertRaises(ValueError):
            self.check(invoice, db)

    def test_cashier_required_once_field_exists(self):
        self.cashier_field = SimpleNamespace(options="\nSilvia")
        self.assertRejected(self.invoice("Ambil Sendiri"))
        self.check(self.invoice("Ambil Sendiri", custom_kasir_bertugas="Silvia"))

    def test_pickup_clears_shipping_address(self):
        invoice = self.invoice("Ambil Sendiri", shipping_address_name="ADDR-1")
        self.check(invoice)
        self.assertEqual(invoice.shipping_address_name, "")

    def test_mode_required(self):
        self.assertRejected(self.invoice(""))

    def test_named_customer_required(self):
        for mode in ("Ambil Sendiri", "Dikirim"):
            for customer in ("", "Pelanggan Umum"):
                with self.subTest(mode=mode, customer=customer):
                    self.assertRejected(self.invoice(mode, customer=customer, shipping_address_name="ADDR-1"))

    def test_customer_mobile_required(self):
        self.assertRejected(self.invoice("Ambil Sendiri"), FakeDb(mobile=" "))

    def test_delivery_requires_customer_address(self):
        self.assertRejected(self.invoice("Dikirim"))
        self.assertRejected(self.invoice("Dikirim", shipping_address_name="ADDR-OTHER"))
        self.check(self.invoice("Dikirim", shipping_address_name="ADDR-1"))
        self.check(self.invoice("Dikirim", customer_address="ADDR-1"))
