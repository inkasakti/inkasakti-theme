import { useState } from "react";
import { CurrencyField, ErrorAlert, Modal, SelectField, TextField } from "../common";
import { canRejectDelivery, deliveryPreview, rejectDeliverySettlement, verifyDeliverySettlement } from "../../api/Receivables";
import { getServerMessage } from "../../utils/serverError";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import usePOSSessionStore from "../../store/posSessionStore";
import { tData, useTranslation } from "../../translation";

const DeliveryVerifyModal = ({ row, context, rejecting, onClose, onDone }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter([context.currency]);
  const { modes, cashiers, cash } = context;
  const [mode, setMode] = useState(() => {
    if (modes.includes(row.mode_of_payment)) return row.mode_of_payment;
    return row.metode_bayar_lapangan === "Cash" ? modes.find((name) => cash.includes(name)) || "" : "";
  });
  const [amount, setAmount] = useState(row.nominal_lapangan);
  const [cashier, setCashier] = useState("");
  const [note, setNote] = useState(rejecting ? "" : row.catatan_verifikasi || "");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const precision = usePOSSessionStore((s) => s.currencyPrecision);
  const { principal, fee, change, excess, missingProof } = deliveryPreview(row, context, mode, amount, row.reference_doctype === "Sales Order" ? 0 : precision);
  const invalid = rejecting ? !canRejectDelivery(note)
    : !mode || !(principal > 0) || excess > 0 || missingProof || (cashiers.length > 0 && !cashier);
  const action = rejecting ? __("Reject") : __("Verify & settle");

  const submit = async (event) => {
    event.preventDefault();
    if (saving || invalid) return;
    setSaving(true);
    setError("");
    try {
      const result = rejecting
        ? await rejectDeliverySettlement({ stop_name: row.stop_name, alasan: note })
        : await verifyDeliverySettlement({
            stop_name: row.stop_name, mode_of_payment: mode, amount: Number(amount), kasir_bertugas: cashier, catatan: note.trim(),
          });
      onDone(result);
    } catch (err) {
      setError(getServerMessage(err) || __("Could not save the delivery collection. Check its status before retrying."));
      setSaving(false);
    }
  };

  return (
    <Modal
      title={action}
      subtitle={[row.customer_name || row.customer, row.reference_name, row.ekspedisi, row.driver_nama].filter(Boolean).join(" · ")}
      onClose={saving ? undefined : onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" disabled={saving} onClick={onClose}>{__("Cancel")}</button>
          <button type="submit" form="rc-delivery" className="pos-btn pos-btn-primary" disabled={saving || invalid}>
            {saving ? __("Saving…") : action}
          </button>
        </>
      }
    >
      <ErrorAlert message={error} />
      <form id="rc-delivery" className="rc-delivery" onSubmit={submit}>
        <div className="rc-due">
          <span className="pos-badge pos-badge-unpaid">{row.status_verifikasi_bayar}</span>
          <strong>{money(row.nominal_lapangan, context.currency)}</strong>
          <span>{__("Remaining")} {money(row.sisa_tagihan, context.currency)}</span>
        </div>
        {row.proof_image_url && (
          <a href={row.proof_image_url} target="_blank" rel="noopener noreferrer" className="rc-proof">
            <img src={row.proof_image_url} alt={__("Payment proof")} />
            {__("Enlarge proof")}
          </a>
        )}
        {rejecting && row.catatan_verifikasi && <p>{row.catatan_verifikasi}</p>}
        {!rejecting && (
          <>
            <CurrencyField
              label={__("Amount received")} value={amount} onChange={setAmount} min={0} required
              error={excess > 0 ? __("Amount is more than the remaining balance.") : amount !== "" && !(amount > 0) ? __("Enter an amount above zero.") : ""}
            />
            <SelectField
              label={__("Mode of payment")} value={mode} onChange={setMode} required placeholder={__("Select payment method")}
              options={modes.map((name) => ({ value: name, label: tData(name) }))}
              error={missingProof ? __("This payment method requires proof from the driver.") : ""}
            />
            {cashiers.length > 0 && (
              <SelectField label={__("Cashier on duty")} value={cashier} onChange={setCashier} required placeholder={__("Select cashier on duty")} options={cashiers} />
            )}
            <div className="rc-dp-figures" aria-live="polite">
              <div><span>{__("Principal")}</span><strong>{money(principal)}</strong></div>
              <div><span>{__("Payment fee")}</span><strong>{money(fee)}</strong></div>
              <div><span>{__("Total")}</span><strong>{money(principal + fee)}</strong></div>
            </div>
            {change > 0 && <p className="rc-money">{__("Change")} {money(change)}</p>}
          </>
        )}
        <TextField label={rejecting ? __("Rejection reason") : __("Notes")} multiline rows={2} value={note} onChange={setNote} required={rejecting} />
      </form>
    </Modal>
  );
};

export default DeliveryVerifyModal;
