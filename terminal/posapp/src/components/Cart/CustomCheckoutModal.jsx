import { useEffect, useState } from "react";
import { Modal, CurrencyField, SelectField, CheckboxField } from "../common";
import { useTranslation } from "../../translation";
import { createOrder, getCheckoutSettings } from "../../api/CustomOrder";
import { fetchProfile } from "../../api/POSProfile";
import usePOSSessionStore from "../../store/posSessionStore";
import useCartStore from "../../store/cartStore";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { splitCart, dpMinimum, quotationOf, isNamedCustomer } from "../../utils/customOrder";
import { computeCartTotals } from "../../utils/tax";
import { roundCurrency } from "../../utils/number";
import { getServerMessage } from "../../utils/serverError";
import { toastSuccess } from "../../store/toastStore";
import { genOfflineId } from "../../engine/outbox";

// Baris custom dibayar sebagai Sales Order + DP atau lunas (bukan invoice POS). Server yang menghitung ulang harga dan menegakkan aturan DP;
// angka di sini hanya default dan pencegah salah ketik.
const CustomCheckoutModal = ({ onClose, onDone }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const openingDetail = usePOSSessionStore((s) => s.openingDetail);
  const items = useCartStore((s) => s.items);
  const customer = useCartStore((s) => s.customer);
  const discountOn = useCartStore((s) => s.discountOn);
  const discountPercentage = useCartStore((s) => s.discountPercentage);
  const taxTemplateRows = usePOSSessionStore((s) => s.taxTemplateRows);
  const currencyPrecision = usePOSSessionStore((s) => s.currencyPrecision);
  const walkInCustomer = usePOSSessionStore((s) => s.walkInCustomer);
  const kasir = useCartStore((s) => s.fulfillment.custom_kasir_bertugas);
  const { custom, ready } = splitCart(items);
  // Sama dengan perhitungan keranjang (diskon order + pajak POS Profile) hanya untuk baris custom; server menghitung ulang.
  const { totalBefore, totals } = (() => {
    const net = roundCurrency(custom.reduce((sum, line) => sum + line.amount, 0), currencyPrecision);
    return {
      totalBefore: net,
      totals: computeCartTotals({ items: custom, taxTemplateRows, netTotal: net, discountOn, discountPercentage, precision: currencyPrecision }),
    };
  })();
  const total = Math.round(totals.grandTotal);

  const [cfg, setCfg] = useState(null);
  const [modes, setModes] = useState([]);
  const [mode, setMode] = useState("");
  const [dp, setDp] = useState(0);
  const [payType, setPayType] = useState("dp");
  const [perjanjian, setPerjanjian] = useState(false);
  const [clientKey] = useState(genOfflineId); // satu kunci per sesi modal: ulang kirim tidak membuat pesanan ganda
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getCheckoutSettings(), fetchProfile(openingDetail.pos_profile)])
      .then(([settings, profile]) => {
        const names = (profile?.payments ?? []).map((row) => row.mode_of_payment);
        setCfg(settings);
        setModes(names);
        setMode(names[0] ?? "");
        setDp(dpMinimum(total, settings.dp_persen));
      })
      .catch((e) => setError(getServerMessage(e) || __("Failed to load checkout settings")));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openingDetail.pos_profile]);

  const minimum = cfg ? dpMinimum(total, cfg.dp_persen) : 0;
  const needPerjanjian = !!cfg && total > cfg.batas_perjanjian;
  const isFull = payType === "full";
  const dpAmount = isFull ? total : Math.round(Number(dp) || 0);
  const dpProblem = !cfg || isFull
    ? ""
    : dpAmount <= 0
      ? __("Down payment must be more than 0.")
      : dpAmount > total
        ? __("Down payment cannot exceed the total.")
        : dpAmount < minimum && !cfg.boleh_dp_kurang
          ? __("Minimum down payment is {amount}.", { amount: money(minimum) })
          : "";
  const customerProblem = isNamedCustomer(customer, walkInCustomer) ? "" : __("Select a named customer in the cart first.");
  const canSubmit = !!cfg && !!mode && !dpProblem && !customerProblem && (!needPerjanjian || perjanjian) && !pending;

  const submit = async () => {
    if (!canSubmit) return;
    setPending(true);
    setError("");
    try {
      const { sales_order } = await createOrder({
        customer,
        client_key: clientKey,
        lines: custom.map((line) => ({ spec: line.custom, qty: line.qty })),
        dp: { mode_of_payment: mode, amount: dpAmount },
        perjanjian: perjanjian ? 1 : 0,
        discount_percentage: parseFloat(discountPercentage) || 0,
        apply_discount_on: discountOn || "Grand Total",
        kasir_bertugas: kasir || null,
        opening_entry: openingDetail.name,
        quotation: quotationOf(custom) || null,
      });
      useCartStore.setState((s) => ({ items: s.items.filter((i) => !i.custom) }));
      toastSuccess(__("Sales Order {name} created", { name: sales_order }));
      onDone(ready.length > 0);
    } catch (e) {
      setError(getServerMessage(e) || __("Failed to create custom order"));
      setPending(false);
    }
  };

  return (
    <Modal
      title={__("Custom order")}
      subtitle={__("Custom items are paid as a Sales Order, with a down payment or in full.")}
      onClose={pending ? undefined : onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" disabled={pending} onClick={onClose}>
            {__("Cancel")}
          </button>
          <button type="button" className="pos-btn pos-btn-primary" disabled={!canSubmit} onClick={submit}>
            {pending ? __("Saving…") : isFull ? __("Create order and pay in full") : __("Create order and pay down payment")}
          </button>
        </>
      }
    >
      <ul className="list-unstyled mb-2">
        {custom.map((line) => (
          <li key={line.custom_line_id} className="d-flex justify-content-between" style={{ fontSize: 13 }}>
            <span>
              {line.item_name || line.item_code} × {line.qty}
              {line.custom?.konfigurasi ? ` (${line.custom.konfigurasi})` : ""}
            </span>
            <span>{money(line.amount)}</span>
          </li>
        ))}
      </ul>
      {totals.discountAmount > 0 && (
        <div className="d-flex justify-content-between" style={{ fontSize: 13 }}>
          <span>{__("Discount")}</span>
          <span>– {money(totals.discountAmount)}</span>
        </div>
      )}
      {totals.totalTax > 0 && (
        <div className="d-flex justify-content-between" style={{ fontSize: 13 }}>
          <span>{__("Taxes")}</span>
          <span>{money(totals.totalTax)}</span>
        </div>
      )}
      {(totals.discountAmount > 0 || totals.totalTax > 0) && (
        <div className="d-flex justify-content-between text-muted" style={{ fontSize: 12 }}>
          <span>{__("Subtotal")}</span>
          <span>{money(totalBefore)}</span>
        </div>
      )}
      <div className="d-flex justify-content-between fw-semibold mb-3">
        <span>{__("Total")}</span>
        <span>{money(total)}</span>
      </div>
      {ready.length > 0 && (
        <p className="text-muted" style={{ fontSize: 12 }}>
          {__("Ready stock items stay in the cart and are paid next.")}
        </p>
      )}
      {cfg && (
        <>
          <SelectField
            label={__("Payment method")}
            value={mode}
            onChange={setMode}
            options={modes}
            disabled={pending}
          />
          <SelectField
            label={__("Payment type")}
            value={payType}
            onChange={setPayType}
            options={[
              { label: __("Down payment"), value: "dp" },
              { label: __("Full payment"), value: "full" },
            ]}
            disabled={pending}
          />
          {!isFull && (
            <CurrencyField
              label={__("Down payment")}
              value={dp}
              onChange={setDp}
              disabled={pending}
              error={dpProblem}
              help={cfg.boleh_dp_kurang ? undefined : __("Minimum down payment is {amount}.", { amount: money(minimum) })}
            />
          )}
          <CheckboxField
            label={needPerjanjian ? __("Written agreement made (required)") : __("Written agreement made")}
            checked={perjanjian}
            onChange={setPerjanjian}
            disabled={pending}
          />
        </>
      )}
      {customerProblem && <div className="text-danger mt-2" role="alert" style={{ fontSize: 13 }}>{customerProblem}</div>}
      {error && <div className="text-danger mt-2" role="alert" style={{ fontSize: 13 }}>{error}</div>}
    </Modal>
  );
};

export default CustomCheckoutModal;
