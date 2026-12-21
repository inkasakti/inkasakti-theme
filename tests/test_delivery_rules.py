import json
import unittest

from inkasakti_theme.delivery.rules import (
	DeliveryRuleError,
	append_client_key,
	can_transition_trip,
	compute_delivery_fee,
	has_client_key,
	initial_payment_status,
	validate_complete,
	validate_depart,
)
from inkasakti_theme.pos_payment.fees import Rule


class DeliveryRulesTests(unittest.TestCase):
	def test_dp_qris_then_delivery_cash_or_transfer_zero_fee(self):
		rules = {
			"QRIS": Rule("QRIS", True, 1, 0),
			"Transfer BCA": Rule("Transfer BCA", True, 0, 0),
		}
		for mode in ("Transfer BCA", "Cash", None):
			self.assertEqual(compute_delivery_fee(5000000, 2500000, mode, rules, 0), (0.0, ""))
		self.assertEqual(compute_delivery_fee(5000000, 2500000, "QRIS", rules, 0),
			(25000.0, "Biaya layanan QRIS 1%"))

	def test_fee_threshold_uses_invoice_total_and_rounds_only_the_settlement_fee(self):
		rules = {"QRIS": Rule("QRIS", True, 1, 4000000, "Layanan")}
		self.assertEqual(compute_delivery_fee(4000000, 1250, "QRIS", rules), (0.0, ""))
		self.assertEqual(compute_delivery_fee(4000001, 1250, "QRIS", rules), (12.0, "Layanan"))
		self.assertEqual(compute_delivery_fee(4000001, 1250, "QRIS", rules, 2), (12.5, "Layanan"))
		self.assertEqual(compute_delivery_fee(4000001, 0, "QRIS", rules), (0.0, ""))

	def test_trip_transitions_only_allow_cancellation_before_departure(self):
		allowed = {
			"Draft": ("Siap Berangkat", "Dibatalkan"),
			"Siap Berangkat": ("Dalam Perjalanan", "Dibatalkan"),
			"Dalam Perjalanan": ("Selesai",),
			"Selesai": (),
			"Dibatalkan": (),
			"Unknown": (),
		}
		for current, targets in allowed.items():
			for target in allowed:
				self.assertEqual(can_transition_trip(current, target), target in targets, (current, target))

	def test_validate_depart_blocks_unchecked_missing_address_or_unapproved(self):
		stop = {"barang_cocok": 1, "alamat": "Jl. Mawar"}
		for status, stops, user in (
			("Siap Berangkat", [stop, dict(stop, barang_cocok=0)], "lead"),
			("Siap Berangkat", [stop, dict(stop, alamat=" ")], "lead"),
			("Siap Berangkat", [stop], None),
			("Siap Berangkat", [], "lead"),
			("Draft", [stop], "lead"),
			("Dibatalkan", [stop], "lead"),
		):
			with self.subTest(status=status, stops=stops, user=user), self.assertRaises(DeliveryRuleError):
				validate_depart(status, stops, wajib_mengetahui=True, mengetahui_user=user)
		validate_depart("Siap Berangkat", [stop], wajib_mengetahui=True, mengetahui_user="lead")
		validate_depart("Draft", [stop], wajib_mengetahui=False, mengetahui_user=None)
		with self.assertRaises(DeliveryRuleError):
			validate_depart("Selesai", [stop], wajib_mengetahui=False, mengetahui_user=None)

	def test_complete_requires_trip_in_progress_and_every_stop_finished(self):
		stops = [{"status_kirim": "Terkirim"}, {"status_kirim": "Gagal Kirim"}]
		validate_complete("Dalam Perjalanan", stops)
		for status, rows in (("Siap Berangkat", stops), ("Dalam Perjalanan", []),
			("Dalam Perjalanan", stops + [{"status_kirim": "Diantar"}])):
			with self.assertRaises(DeliveryRuleError):
				validate_complete(status, rows)

	def test_synced_client_keys_handles_multiple_distinct_actions_on_same_stop(self):
		self.assertFalse(has_client_key(None, "deliver"))
		keys = append_client_key(None, "deliver")
		keys = append_client_key(keys, "payment")
		self.assertTrue(has_client_key(keys, "deliver"))
		self.assertTrue(has_client_key(keys, "payment"))
		self.assertFalse(has_client_key(keys, "pay"))
		self.assertEqual(json.loads(append_client_key(keys, "deliver")), ["deliver", "payment"])
		self.assertEqual(json.loads(append_client_key(keys, "")), ["deliver", "payment"])
		self.assertEqual(json.loads(append_client_key('["deliver", "deliver"]', "payment")), ["deliver", "payment"])

	def test_keeps_only_last_fifty_actions(self):
		keys = None
		for i in range(52):
			keys = append_client_key(keys, str(i))
		self.assertEqual(json.loads(keys), [str(i) for i in range(2, 52)])

	def test_corrupt_sync_history_cannot_be_silently_replaced(self):
		for stored in ("[", "{}", '[1]'):
			with self.assertRaises(DeliveryRuleError):
				append_client_key(stored, "payment")

	def test_initial_payment_status(self):
		self.assertEqual(initial_payment_status(100, 100, 0), "Lunas")
		self.assertEqual(initial_payment_status(100, 50, 50), "DP")
		self.assertEqual(initial_payment_status(100, 0, 100), "Belum Lunas")
