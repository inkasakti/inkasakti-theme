"""Uji DP dan bayar lunas pesanan custom sebagai user kasir; semua di-rollback.

Dari folder sites di bench: ../env/bin/python ../apps/inkasakti_theme/scripts/verify_pos_dp.py <site> <user-kasir>
"""
import sys
import traceback

import frappe

site, user = sys.argv[1:3]
frappe.init(site, sites_path=".")
frappe.connect()
frappe.db.commit = lambda *a, **k: None  # semua di-rollback
frappe.enqueue = lambda *a, **k: None
frappe.set_user(user)
from inkasakti_theme.custom_order import orders
from inkasakti_theme.pos_payment import settle

item = frappe.db.get_value("Item", {"item_name": ["like", "%bantal%"], "is_sales_item": 1, "has_variants": 0, "disabled": 0})
customer = frappe.db.get_value("Customer", {"customer_name": ["like", "Farhan%"], "disabled": 0})
orders._lines = lambda _x: [{"item_code": item, "qty": 1, "rate": 100000, "price_list_rate": 100000}]
cashiers = settle._cashiers()
shift = settle.find_open_shift()
print("item:", item, "| pelanggan:", customer, "| kasir:", cashiers, "| metode:", shift and settle._modes(shift))
for label, amount in (("dp", 50000), ("lunas", 100000)):
    try:
        out = orders.create_order({"customer": customer, "client_key": "verify-" + label, "lines": [],
            "dp": {"mode_of_payment": settle._modes(shift)[0], "amount": amount}, "perjanjian": 1,
            "kasir_bertugas": cashiers[0] if cashiers else None})
        print("OK", label, out, frappe.db.get_value("Sales Order", out["sales_order"], ["grand_total", "advance_paid"]))
    except Exception as e:
        traceback.print_exc(file=sys.stdout)
        print("GAGAL", label, type(e).__name__, e)
    finally:
        frappe.db.rollback()
print("sisa verify:", frappe.get_all("Sales Order", filters={"custom_ik_client_key": ["like", "verify-%"]}, ignore_permissions=True))
frappe.destroy()
