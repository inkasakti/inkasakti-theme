import { useEffect, useState } from "react";
import "./style.css";
import { CurrencyField, ErrorAlert, Modal, SelectField } from "../common";
import { fetchDpPaymentContext, postCustomDpPayment } from "../../api/Receivables";
import { validateDpPayment } from "../../utils/receivables";
import { getServerMessage } from "../../utils/serverError";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { tData, useTranslation } from "../../translation";

const modeName = (mode) => (typeof mode === "string" ? mode : mode?.mode_of_payment || mode?.name || "");

/** Terima pembayaran DP/pelunasan pesanan custom (Sales Order). Server menolak bila sisa berubah (expected_remaining). */
const CustomDpPayModal = ({ salesOrder, onClose, onDone }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const [ctx, setCtx] = useState(null);
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState("");
  const [cashier, setCashier] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let live = true;
    fetchDpPaymentContext(salesOrder)
      .then((data) => {
        if (!live) return;
        const available = (data.modes ?? []).map(modeName).filter(Boolean);
        setCtx(data);
        setMode((prev) => (prev && available.includes(prev) ? prev : available[0] ?? ""));
      })
      .catch((err) => live && setError(getServerMessage(err) || __("Could not load payment details. Check your connection and try again.")));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [salesOrder, reloadKey]);

  const modes = (ctx?.modes ?? []).map(modeName).filter(Boolean);
  const cashiers = ctx?.cashiers ?? [];
  const invalid = validateDpPayment(amount, ctx?.remaining);
  const amountError = amount === "" ? "" : invalid === "invalid" ? __("Enter an amount above zero.") : invalid === "exceeds" ? __("Amount is more than the remaining balance.") : "";
  const blocked = !ctx || submitting || invalid !== "" || !mode || (cashiers.length > 0 && !cashier);

  const submit = (event) => {
    event.preventDefault();
    if (blocked) return;
    setError("");
    setSubmitting(true);
    postCustomDpPayment({
      sales_order: salesOrder,
      amount: Math.round(Number(amount)),
      mode_of_payment: mode,
      kasir_bertugas: cashier,
      expected_remaining: ctx.remaining,
    })
      .then(onDone)
      .catch((err) => {
        setSubmitting(false);
        setError(getServerMessage(err) || __("Connection lost. Close this dialog and check the order before trying again."));
        setReloadKey((n) => n + 1);
      });
  };

  return (
    <Modal
      title={__("Pay DP")}
      subtitle={ctx ? `${ctx.customer_name || ctx.customer} · ${ctx.sales_order}` : salesOrder}
      onClose={submitting ? undefined : onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" disabled={submitting} onClick={onClose}>
            {__("Cancel")}
          </button>
          <button type="submit" form="ik-dp-pay" className="pos-btn pos-btn-primary" disabled={blocked}>
            {submitting ? __("Saving…") : __("Save payment")}
          </button>
        </>
      }
    >
      <ErrorAlert message={error}>
        {!ctx && (
          <button type="button" className="pos-btn pos-btn-secondary co-retry" onClick={() => { setError(""); setReloadKey((n) => n + 1); }}>
            {__("Retry")}
          </button>
        )}
      </ErrorAlert>
      {!ctx && !error && (
        <div className="text-center py-3">
          <span className="spinner-border spinner-border-sm" role="status" aria-label={__("Loading...")} />
        </div>
      )}
      {ctx && (
        <form id="ik-dp-pay" onSubmit={submit}>
          <div className="rc-dp-figures mb-3">
            <div>
              <span>{__("Total")}</span>
              <strong>{money(ctx.total)}</strong>
            </div>
            <div>
              <span>{__("DP paid")}</span>
              <strong>{money(ctx.dp_paid)}</strong>
            </div>
            <div className="rc-dp-remaining">
              <span>{__("Remaining")}</span>
              <strong>{money(ctx.remaining)}</strong>
            </div>
          </div>

          <div className="d-flex align-items-end gap-2">
            <div className="flex-fill">
              <CurrencyField label={__("Amount received")} value={amount} onChange={setAmount} min={0} required error={amountError} autoFocus />
            </div>
            <button type="button" className="pos-btn pos-btn-secondary rc-dp-full" disabled={!(ctx.remaining > 0)} onClick={() => setAmount(ctx.remaining)}>
              {__("Pay full")}
            </button>
          </div>

          <SelectField
            label={__("Mode of payment")}
            value={mode}
            onChange={setMode}
            required
            options={modes.map((name) => ({ value: name, label: tData(name) }))}
          />
          {cashiers.length > 0 && (
            <SelectField label={__("Cashier on duty")} value={cashier} onChange={setCashier} required placeholder={__("Select cashier on duty")} options={cashiers} />
          )}
        </form>
      )}
    </Modal>
  );
};

export default CustomDpPayModal;
