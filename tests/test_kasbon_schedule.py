import datetime as dt
import importlib.util
import unittest

from tests.helpers import APP, load_hooks

spec = importlib.util.spec_from_file_location("schedule", APP / "kasbon" / "schedule.py")
schedule = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schedule)


class KasbonScheduleTest(unittest.TestCase):
	def test_even_split(self):
		self.assertEqual(schedule.split(8_000_000, 8), [1_000_000] * 8)

	def test_last_installment_takes_remainder(self):
		rows = schedule.split(1_000_000, 3)
		self.assertEqual(rows, [333_333, 333_333, 333_334])
		self.assertEqual(sum(rows), 1_000_000)

	def test_rejects_bad_input(self):
		for amount, n in ((0, 1), (-5, 1), (1000, 0), (1000, schedule.MAX_INSTALLMENTS + 1), (2, 3)):
			with self.assertRaises(ValueError, msg=(amount, n)):
				schedule.split(amount, n)

	def test_monthly_dates_clamp_to_month_end(self):
		rows = schedule.build(3_000_000, 3, dt.date(2027, 1, 31))
		self.assertEqual([r["due_date"] for r in rows], [dt.date(2027, 1, 31), dt.date(2027, 2, 28), dt.date(2027, 3, 31)])

	def test_dates_cross_year(self):
		rows = schedule.build(2_000_000, 2, dt.date(2026, 12, 25))
		self.assertEqual(rows[1]["due_date"], dt.date(2027, 1, 25))


	def test_salary_slip_hooks_exist(self):
		events = load_hooks().doc_events["Salary Slip"]
		payroll = (APP / "kasbon" / "payroll.py").read_text(encoding="utf-8")
		for event, path in events.items():
			self.assertEqual(path, f"inkasakti_theme.kasbon.payroll.{event}")
			self.assertIn(f"def {event}(", payroll)


if __name__ == "__main__":
	unittest.main()
