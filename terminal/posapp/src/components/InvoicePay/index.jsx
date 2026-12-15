import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./style.css";
import { postPaymentInvoice } from "../../api/Invoice";
import { updateQueuedInvoice } from "../../engine/outbox";
import { fetchProfile } from "../../api/POSProfile";
import usePOSSessionStore from "../../store/posSessionStore";
import useCartStore from "../../store/cartStore";
import { Modal, CurrencyField, NumberField, CheckboxField, DateField, ErrorAlert } from "../common";
import Icon from "../common/Icon";
import { roundCurrency } from "../../utils/number";
import { getServerMessage } from "../../utils/serverError";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { getLanguage, tData, useTranslation } from "../../translation";
import { cachedPaymentRules, fetchPaymentRules } from "../../api/PaymentRules";
import { buildPaymentPayload, computeFees, missingProofs, requiresProof, totalFees } from "../../utils/paymentRules";
import { getPrinter } from "../../utils/receiptPrint";
import useEngineSettingsStore from "../../engine/settingsStore";
import useConnectivityStore from "../../engine/connectivity";
import ProofCamera from "./ProofCamera";

// Today as YYYY-MM-DD in the terminal's own timezone (the earliest settle-by date).
const localToday = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

const InvoicePay = ({ onClose, grandTotal, taxes, onComplete }) => {
  const { __ } = useTranslation();
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [paymentModes, setPaymentModes] = useState([]);
  const [loadingModes, setLoadingModes] = useState(true);
  // POS Profile "Allow Partial Payment": a down payment now, the rest stays on the invoice as a receivable.
  const [allowPartial, setAllowPartial] = useState(false);
  const [dueDate, setDueDate] = useState(localToday);
  const openingDetail = usePOSSessionStore((s) => s.openingDetail);
  const money = useCurrencyFormatter();
  const currencyPrecision = usePOSSessionStore((s) => s.currencyPrecision);
  const currencyCode = usePOSSessionStore((s) => s.currencyCode);
  const companyCurrency = usePOSSessionStore((s) => s.companyCurrency);
  // ERPNext only redeems loyalty points in the company's currency (see
  // easy_pos.api.pos._save_sales_invoice), so hide redemption on a profile
  // that sells in another currency.
  const loyaltyRedemptionBlocked = currencyCode !== companyCurrency;
  const floatPrecision = usePOSSessionStore((s) => s.floatPrecision);
  const printReceiptOnOrderComplete = usePOSSessionStore((s) => s.printReceiptOnOrderComplete);

  useEffect(() => {
    fetchProfile(openingDetail.pos_profile).then((data) => {
      const modes = data?.payments ?? [];
      setPaymentModes(modes);
      setAllowPartial(Boolean(data?.allow_partial_payment));
      setLoadingModes(false);
    });
  }, [openingDetail.pos_profile]);

  const customer = useCartStore((s) => s.customer);
  const customerName = useCartStore((s) => s.customerName);
  const items = useCartStore((s) => s.items);
  const freeItems = useCartStore((s) => s.freeItems);
  const payments = useCartStore((s) => s.payments);
  const salesInvoiceName = useCartStore((s) => s.salesInvoiceName);
  const pendingOfflineId = useCartStore((s) => s.pendingOfflineId);
  const setPendingOfflineId = useCartStore((s) => s.setPendingOfflineId);
  const discountOn = useCartStore((s) => s.discountOn);
  const discountPercentage = useCartStore((s) => s.discountPercentage);
  const couponCode = useCartStore((s) => s.couponCode);
  const updatePayment = useCartStore((s) => s.updatePayment);
  const setPaymentProof = useCartStore((s) => s.setPaymentProof);
  // Aturan dari cache perangkat langsung dipakai; server memperbaruinya di latar.
  const [paymentRules, setPaymentRules] = useState(() => cachedPaymentRules().rules);
  const [rulesReady, setRulesReady] = useState(() => cachedPaymentRules().cached);
  const [cameraFor, setCameraFor] = useState("");

  useEffect(() => {
    fetchPaymentRules().then((data) => {
      setPaymentRules(data.rules);
      setRulesReady(true); // tanpa cache & tanpa koneksi: lanjut tanpa aturan, server tetap memeriksa
    });
  }, []);
  const resetCart = useCartStore((s) => s.resetCart);
  const loyaltyProgram = useCartStore((s) => s.loyaltyProgram);
  const loyaltyPointsBalance = useCartStore((s) => s.loyaltyPointsBalance);
  const loyaltyConversionFactor = useCartStore((s) => s.loyaltyConversionFactor);

  const [redeemLoyaltyPoints, setRedeemLoyaltyPoints] = useState(false);
  const [pointsToRedeem, setPointsToRedeem] = useState("");

  const paidAmount = roundCurrency(
    payments.reduce((sum, row) => sum + (parseFloat(row.amount) || 0), 0),
    currencyPrecision,
  );

  // Redemption value can't exceed either the customer's balance or the
  // invoice total — mirrors erpnext's own validate_loyalty_points, which
  // frappe.throws if loyalty_amount ends up bigger than the total. Capping
  // client-side here just avoids a round trip to hit that error.
  const maxRedeemablePoints =
    loyaltyConversionFactor > 0
      ? Math.max(0, Math.min(loyaltyPointsBalance, Math.floor(grandTotal / loyaltyConversionFactor)))
      : 0;
  const loyaltyAmount =
    redeemLoyaltyPoints && loyaltyConversionFactor > 0
      ? roundCurrency((parseFloat(pointsToRedeem) || 0) * loyaltyConversionFactor, currencyPrecision)
      : 0;

  const balanceDue = roundCurrency(grandTotal - paidAmount - loyaltyAmount, currencyPrecision);
  const isPartial = allowPartial && balanceDue > 0;

  // Inkasakti: biaya per metode bayar dihitung dari porsi tiap baris (server menghitung ulang).
  const feeLines = computeFees(grandTotal, payments, paymentRules, currencyPrecision);
  const feeTotal = roundCurrency(totalFees(feeLines), currencyPrecision);
  const totalTagihan = roundCurrency(grandTotal + feeTotal, currencyPrecision);
  const feeFor = (mode) => feeLines.find((line) => line.mode_of_payment === mode)?.biaya || 0;
  const missingProofModes = missingProofs(payments, paymentRules);
  const paymentRowFor = (mode) => payments.find((row) => row.mode_of_payment === mode);

  const formatAmount = (value) => money(value);

  const getPaymentAmount = (mode_of_payment) =>
    payments.find((row) => row.mode_of_payment === mode_of_payment)?.amount ?? "";

  const buildCleanItems = () => [
    ...items.map(
      ({
        item_code, qty, rate, amount, serial_no, batch_no,
        discount_amount, discount_percentage, price_list_rate, pricing_rules, item_tax_template,
      }) => ({
        item_code, qty, rate, amount, serial_no, batch_no,
        discount_amount, discount_percentage, price_list_rate,
        pricing_rules: pricing_rules?.length ? pricing_rules.join(",") : undefined,
        item_tax_template,
      }),
    ),
    ...freeItems.map(({ item_code, qty, rate, uom, pricing_rules }) => ({
      item_code, qty, rate, amount: 0, is_free_item: 1, uom,
      pricing_rules: pricing_rules || undefined,
    })),
  ];

  const buildInvoicePayload = () => {
    const redeemedPoints = redeemLoyaltyPoints ? Math.floor(parseFloat(pointsToRedeem) || 0) : 0;
    return {
      ...useCartStore.getState().fulfillment,
      customer,
      items: buildCleanItems(),
      payments: buildPaymentPayload(payments, feeLines),
      sales_invoice: salesInvoiceName,
      ...(isPartial ? { due_date: dueDate } : {}),
      apply_discount_on: discountOn || undefined,
      additional_discount_percentage: roundCurrency(parseFloat(discountPercentage) || 0, floatPrecision),
      taxes,
      loyalty_program: loyaltyProgram || undefined,
      redeem_loyalty_points: redeemedPoints > 0 ? 1 : 0,
      loyalty_points: redeemedPoints,
    };
  };

  // Bare-bones client-rendered receipt for an invoice that only exists in the
  // local offline queue (engine/outbox.js) — there's no real Sales Invoice on
  // the server yet, so the STRUK page (which needs one) isn't reachable. Reprints
  // with the real receipt automatically once the queue entry syncs and
  // the cashier reopens it from Invoices/Sync.
  const buildOfflineReceiptHtml = (displayId) => {
    const escape = (value) => String(value).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
    const rows = [
      ...items.map((row) => ({ label: row.item_code, qty: row.qty, amount: row.amount })),
      ...freeItems.map((row) => ({ label: __("{item} (Free)", { item: row.item_code }), qty: row.qty, amount: 0 })),
    ];
    const itemRows = rows
      .map(
        (row) =>
          `<tr><td>${escape(row.label)}</td><td style="text-align:center">${escape(row.qty)}</td><td style="text-align:end">${formatAmount(row.amount)}</td></tr>`,
      )
      .join("");
    const paymentRows = payments
      .filter((row) => parseFloat(row.amount) > 0)
      .map((row) => `<tr><td colspan="2">${escape(tData(row.mode_of_payment))}</td><td style="text-align:end">${formatAmount((parseFloat(row.amount) || 0) + feeFor(row.mode_of_payment))}</td></tr>`)
      .join("");
    const feeRows = feeLines
      .map((line) => `<tr><td colspan="2">${escape(line.description)}</td><td style="text-align:end">${formatAmount(line.biaya)}</td></tr>`)
      .join("");
    return `<!doctype html><html lang="${getLanguage()}" dir="${document.documentElement.dir || "ltr"}"><head><title>${__("Receipt")} — ${escape(displayId)}</title><style>
      @page{margin:0}body{box-sizing:border-box;font:10pt Arial,sans-serif;width:80mm;max-width:100%;padding:3mm;margin:0;color:#222}
      h3{margin:0 0 2px}
      .muted{color:#777;font-size:12px}
      table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}
      td{padding:3px 0}
      .banner{background:#fff3cd;color:#7a5b00;padding:6px 10px;font-size:12px;border-radius:4px;margin:10px 0}
      .total{border-top:1px solid #333;margin-top:8px;padding-top:6px;font-weight:bold;display:flex;justify-content:space-between}
    </style></head><body>
      <h3>${__("Receipt")}</h3>
      <div class="muted">${escape(displayId)}</div>
      <div class="banner">${__("Offline — pending sync. Reprint from Invoices once synced.")}</div>
      <div class="muted">${__("Customer")}: ${escape(customerName || customer || __("Walk-in"))}</div>
      <table>${itemRows}${feeRows}</table>
      <table>${paymentRows}</table>
      <div class="total"><span>${__("Grand Total")}</span><span>${formatAmount(totalTagihan)}</span></div>
      <script>window.print();</script>
    </body></html>`;
  };

  // Closes out the cart and opens the STRUK page, which prints when auto print is on.
  const autoPrint = printReceiptOnOrderComplete || getPrinter().autoPrint;
  const finishCheckout = (data, receiptTab) => {
    const invoiceName = data?.name;
    if (invoiceName) {
      if (receiptTab && data?.__offline) {
        receiptTab.document.open();
        receiptTab.document.write(buildOfflineReceiptHtml(invoiceName));
        receiptTab.document.close();
      } else {
        receiptTab?.close();
      }
      onComplete?.({
        invoiceName,
        grandTotal: totalTagihan,
        amountPaid: roundCurrency(paidAmount + feeTotal, currencyPrecision),
        changeDue: balanceDue < 0 ? roundCurrency(-balanceDue, currencyPrecision) : 0,
      });
      resetCart();
      onClose();
      if (!data?.__offline) {
        navigate(`/posapp/invoices/${encodeURIComponent(invoiceName)}/receipt`, { state: { autoPrint } });
      }
    } else {
      receiptTab?.close();
      setError(__("Failed to complete payment"));
    }
  };

  const validatePayment = () => {
    if (!customer) {
      setError(__("Please select a customer"));
      return false;
    }
    if (items.length < 1) {
      setError(__("Please add one or more items to the cart"));
      return false;
    }
    if (payments.length < 1 || paidAmount <= 0) {
      setError(__("Please enter an amount for at least one payment mode"));
      return false;
    }
    if (missingProofModes.length) {
      setError(`Ambil foto bukti transfer: ${missingProofModes.join(", ")}`);
      return false;
    }
    if (balanceDue > 0 && !allowPartial) {
      setError(__("Payment must cover the full total. Turn on Allow Partial Payment in the POS Profile to take a down payment."));
      return false;
    }
    if (isPartial && (!dueDate || dueDate < localToday())) {
      setError(__("The settle-by date can't be before today."));
      return false;
    }
    return true;
  };

  const submitManualPayment = () => {
    setError("");
    setSubmitting(true);
    // Only an offline sale needs its own tab (its receipt is built here).
    // Opened synchronously, in the same click, so browsers still attribute it
    // to a user gesture — a window.open() called later inside the postPaymentInvoice
    // .then() (after the network round-trip) loses that gesture and gets
    // silently popup-blocked instead of actually opening a tab.
    const offline = useEngineSettingsStore.getState().offlineModeEnabled && !useConnectivityStore.getState().isOnline;
    const receiptTab = offline && autoPrint ? window.open("", "_blank") : null;
    const invoicePayload = buildInvoicePayload();
    // Resuming a still-queued offline draft (see Cart/index.jsx's selectDraft)
    // updates that same queue row instead of going through create_invoice
    // again, so completing it never queues a second, duplicate offline invoice.
    const paymentPromise = pendingOfflineId
      ? updateQueuedInvoice(pendingOfflineId, {
          invoice: invoicePayload,
          opening_details: openingDetail,
          submit: 1,
          coupon_code: couponCode || undefined,
        }).then((result) => {
          if (result?.synced) {
            setPendingOfflineId("");
            return postPaymentInvoice(
              { ...invoicePayload, sales_invoice: result.name },
              openingDetail,
              1,
              couponCode || undefined,
            );
          }
          return result?.data?.message;
        })
      : postPaymentInvoice(invoicePayload, openingDetail, 1, couponCode || undefined);

    paymentPromise
      .then((data) => {
        setSubmitting(false);
        finishCheckout(data, receiptTab);
      })
      .catch((err) => {
        setSubmitting(false);
        receiptTab?.close();
        setError(getServerMessage(err) || __("Failed to complete payment"));
      });
  };

  const createPaymentInvoice = () => {
    if (!validatePayment()) return;
    submitManualPayment();
  };

  return (
    <Modal
      title={__("Take Payment")}
      subtitle={__("Enter the amount received for each payment mode.")}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" onClick={onClose}>
            {__("Cancel")}
          </button>
          <button
            type="button"
            className="pos-btn pos-btn-primary"
            onClick={createPaymentInvoice}
            disabled={submitting || !rulesReady || missingProofModes.length > 0}
          >
            {submitting ? (
              <>
                <span className="spinner-border spinner-border-sm" role="status" />
                {__("Submitting…")}
              </>
            ) : isPartial ? (
              __("Save Down Payment")
            ) : (
              __("Complete Payment")
            )}
          </button>
        </>
      }
    >
      <ErrorAlert message={error} />

      <div className="invoice-pay-pill mb-3">
        <span className="invoice-pay-pill-label">{__("Grand Total")}</span>
        <span className="invoice-pay-pill-value">{formatAmount(grandTotal)}</span>
      </div>
      {feeTotal > 0 && (
        <div className="invoice-pay-pill mb-3">
          <span className="invoice-pay-pill-label">Total tagihan (+ biaya layanan {formatAmount(feeTotal)})</span>
          <span className="invoice-pay-pill-value">{formatAmount(totalTagihan)}</span>
        </div>
      )}

      {loyaltyProgram && loyaltyPointsBalance > 0 && loyaltyRedemptionBlocked && (
        <div className="mb-3" style={{ fontSize: 12, color: "var(--color-text-muted)" }}>
          {__("Loyalty points can't be redeemed in {currency}. ERPNext only redeems them in the company's currency ({company_currency}).", {
            currency: currencyCode,
            company_currency: companyCurrency,
          })}
        </div>
      )}

      {loyaltyProgram && loyaltyPointsBalance > 0 && !loyaltyRedemptionBlocked && (
        <div className="mb-3">
          <CheckboxField
            label={__("Redeem Loyalty Points ({n} available)", { n: loyaltyPointsBalance })}
            checked={redeemLoyaltyPoints}
            onChange={(checked) => {
              setRedeemLoyaltyPoints(checked);
              if (!checked) setPointsToRedeem("");
            }}
          />
          {redeemLoyaltyPoints && (
            <div className="d-flex align-items-center gap-2">
              <div style={{ flex: 1 }}>
                <NumberField
                  placeholder="0"
                  min={0}
                  max={maxRedeemablePoints}
                  value={pointsToRedeem}
                  onChange={(value) =>
                    setPointsToRedeem(value === "" ? "" : Math.min(value, maxRedeemablePoints))
                  }
                />
              </div>
              <div style={{ fontSize: 12, color: "var(--color-text-muted)", whiteSpace: "nowrap", marginBottom: 14 }}>
                = {formatAmount(loyaltyAmount)}
              </div>
            </div>
          )}
        </div>
      )}

      <label className="pos-field-label">{__("Payment Summary")}</label>

      {loadingModes ? (
        <div className="text-center py-3">
          <span className="spinner-border spinner-border-sm" role="status" />
        </div>
      ) : paymentModes.length === 0 ? (
        <div className="text-muted text-center py-3" style={{ fontSize: 13 }}>
          {__("No payment modes configured for this POS Profile.")}
        </div>
      ) : (
        <div className="invoice-pay-rows mb-3">
          {paymentModes.map((row) => (
            <div className="invoice-pay-row-wrap" key={row.mode_of_payment}>
              <div className="invoice-pay-row">
                <div className="invoice-pay-row-label">
                  {tData(row.mode_of_payment)}
                </div>
                <div className="invoice-pay-row-field">
                  <CurrencyField
                    className="mb-0"
                    placeholder="0"
                    min={0}
                    value={getPaymentAmount(row.mode_of_payment)}
                    onChange={(value) => updatePayment(row.mode_of_payment, value === "" ? 0 : value)}
                  />
                </div>
              </div>
              {feeFor(row.mode_of_payment) > 0 && (
                <div className="ik-pay-fee">+ biaya {formatAmount(feeFor(row.mode_of_payment))} = {formatAmount((parseFloat(getPaymentAmount(row.mode_of_payment)) || 0) + feeFor(row.mode_of_payment))}</div>
              )}
              {requiresProof(row.mode_of_payment, paymentRules) && parseFloat(getPaymentAmount(row.mode_of_payment)) > 0 && (
                <div className="ik-proof">
                  {paymentRowFor(row.mode_of_payment)?.custom_ik_bukti_transfer ? (
                    <>
                      <img className="ik-proof-thumb" src={paymentRowFor(row.mode_of_payment).custom_ik_bukti_transfer} alt="Bukti transfer" />
                      <button type="button" className="pos-btn pos-btn-secondary" onClick={() => setCameraFor(row.mode_of_payment)}>Ganti foto</button>
                    </>
                  ) : (
                    <button type="button" className="pos-btn pos-btn-primary" onClick={() => setCameraFor(row.mode_of_payment)}>📷 Foto Bukti</button>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {missingProofModes.length > 0 && (
        <div className="ik-proof-missing">Ambil foto bukti transfer: {missingProofModes.join(", ")}</div>
      )}

      {cameraFor && (
        <ProofCamera
          modeOfPayment={cameraFor}
          onUse={(photo) => setPaymentProof(cameraFor, photo)}
          onClose={() => setCameraFor("")}
        />
      )}

      {isPartial && paidAmount > 0 && (
        <div className="invoice-pay-credit mb-3">
          <div className="invoice-pay-credit-head">
            <Icon name="hand-coins" />
            {__("Partial payment (down payment)")}
          </div>
          <p className="invoice-pay-credit-text">
            {__("The remaining {amount} is recorded as the customer's receivable. Collect it on delivery, then record it as a Payment Entry.", {
              amount: formatAmount(balanceDue),
            })}
          </p>
          <DateField className="mb-0" label={__("Settle by")} value={dueDate} min={localToday()} onChange={setDueDate} />
        </div>
      )}

      <div className="invoice-pay-summary">
        <div>
          <div className="invoice-pay-figure-label">{__("Paid Amount")}</div>
          <div className="invoice-pay-figure-value">{formatAmount(paidAmount)}</div>
        </div>
        {loyaltyAmount > 0 && (
          <div>
            <div className="invoice-pay-figure-label">{__("Loyalty Redeemed")}</div>
            <div className="invoice-pay-figure-value" style={{ color: "var(--color-success-text)" }}>
              {formatAmount(loyaltyAmount)}
            </div>
          </div>
        )}
        <div>
          <div className="invoice-pay-figure-label">
            {balanceDue > 0 ? (allowPartial ? __("Remaining (receivable)") : __("Balance Due")) : __("Change to Return")}
          </div>
          <div
            className="invoice-pay-figure-value"
            style={{
              color:
                balanceDue > 0
                  ? "var(--color-danger-text)"
                  : balanceDue < 0
                  ? "var(--color-success-text)"
                  : "var(--color-text-secondary)",
            }}
          >
            {formatAmount(Math.abs(balanceDue))}
          </div>
        </div>
      </div>
    </Modal>
  );
};

export default InvoicePay;
