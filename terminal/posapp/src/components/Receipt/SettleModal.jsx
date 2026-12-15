import { useEffect, useState } from "react";
import { ErrorAlert, Modal } from "../common";
import PaymentRows from "../InvoicePay/PaymentRows";
import { fetchSettlement, postSettlement } from "../../api/Receipt";
import { computeFees, missingProofs, nonCashExcess, PROOF_FIELD, totalFees } from "../../utils/paymentRules";
import { roundCurrency } from "../../utils/number";
import { getServerMessage } from "../../utils/serverError";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";

/** Lunasi atau cicil sisa piutang satu invoice. Biaya dan kembalian di sini pratinjau; server menghitung ulang. */
const SettleModal = ({ name, onClose, onDone }) => {
  const money = useCurrencyFormatter();
  const [info, setInfo] = useState(null);
  const [payments, setPayments] = useState([]);
  const [cashier, setCashier] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let live = true;
    fetchSettlement(name)
      .then((data) => live && setInfo(data))
      .catch((err) => live && setError(getServerMessage(err) || "Pelunasan butuh koneksi internet. Coba lagi."));
    return () => {
      live = false;
    };
  }, [name]);

  const change = (mode, values) =>
    setPayments((rows) => [
      ...rows.filter((row) => row.mode_of_payment !== mode),
      { ...rows.find((row) => row.mode_of_payment === mode), mode_of_payment: mode, ...values },
    ]);

  const paid = roundCurrency(payments.reduce((sum, row) => sum + (parseFloat(row.amount) || 0), 0), 2);
  const left = roundCurrency((info?.outstanding ?? 0) - paid, 2);
  const feeLines = info ? computeFees(info.total_belanja, payments, info.rules, info.precision) : [];
  const fees = totalFees(feeLines);
  const excess = nonCashExcess(info?.outstanding, payments, info?.cash);
  const blocked = !info || excess > 0 || submitting || paid <= 0 || missingProofs(payments, info.rules).length > 0 || (info.cashiers.length > 0 && !cashier);

  const submit = (event) => {
    event.preventDefault();
    if (blocked) return;
    setError("");
    setSubmitting(true);
    postSettlement({
      name,
      outstanding: info.outstanding,
      kasir_bertugas: cashier,
      payments: payments
        .filter((row) => parseFloat(row.amount) > 0)
        .map((row) => ({ mode_of_payment: row.mode_of_payment, amount: row.amount, [PROOF_FIELD]: row[PROOF_FIELD] })),
    })
      .then(onDone)
      .catch((err) => {
        setSubmitting(false);
        setError(getServerMessage(err) || "Koneksi terputus. Tutup dialog ini dan periksa struknya sebelum mencoba lagi.");
      });
  };

  return (
    <Modal
      title="Lunasi Piutang"
      subtitle="Isi uang yang diterima. Boleh sebagian."
      onClose={submitting ? undefined : onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" disabled={submitting} onClick={onClose}>
            Batal
          </button>
          <button type="submit" form="ik-settle" className="pos-btn pos-btn-primary" disabled={blocked}>
            {submitting ? "Menyimpan…" : left > 0 ? "Simpan Cicilan" : "Lunasi"}
          </button>
        </>
      }
    >
      <ErrorAlert message={error} />
      {!info && !error && (
        <div className="text-center py-3">
          <span className="spinner-border spinner-border-sm" role="status" aria-label="Memuat" />
        </div>
      )}
      {info && (
        <form id="ik-settle" onSubmit={submit}>
          <div className="invoice-pay-pill mb-3">
            <span className="invoice-pay-pill-label">Sisa piutang</span>
            <span className="invoice-pay-pill-value">{money(info.outstanding)}</span>
          </div>

          {info.cashiers.length > 0 && (
            <label className="pos-field-label d-block mb-3">
              Kasir bertugas<span className="pos-field-required">*</span>
              <select className="form-select form-select-sm mt-1" required value={cashier} onChange={(e) => setCashier(e.target.value)}>
                <option value="">Pilih kasir bertugas</option>
                {info.cashiers.map((option) => <option key={option}>{option}</option>)}
              </select>
            </label>
          )}

          <PaymentRows
            modes={info.modes}
            payments={payments}
            rules={info.rules}
            feeLines={feeLines}
            excess={excess}
            onAmount={(mode, amount) => change(mode, { amount })}
            onProof={(mode, photo) => change(mode, { [PROOF_FIELD]: photo })}
          />

          <div className="invoice-pay-summary">
            <div>
              <div className="invoice-pay-figure-label">{fees > 0 ? "Diterima (+ biaya)" : "Diterima"}</div>
              <div className="invoice-pay-figure-value">{money(paid + fees)}</div>
            </div>
            <div>
              <div className="invoice-pay-figure-label">{excess > 0 ? "Kelebihan" : left < 0 ? "Kembali" : "Sisa setelah ini"}</div>
              <div className="invoice-pay-figure-value" style={{ color: left > 0 || excess > 0 ? "var(--color-danger-text)" : "var(--color-success-text)" }}>
                {money(Math.abs(left))}
              </div>
            </div>
          </div>
        </form>
      )}
    </Modal>
  );
};

export default SettleModal;
