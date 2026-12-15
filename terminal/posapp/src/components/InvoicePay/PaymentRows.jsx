import { useState } from "react";
import "./style.css";
import { CurrencyField } from "../common";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { tData } from "../../translation";
import { missingProofs, PROOF_FIELD, requiresProof } from "../../utils/paymentRules";
import ProofCamera from "./ProofCamera";

/** Nominal per metode bayar, dengan biaya metode dan foto bukti. Dipakai checkout dan Lunasi Piutang. */
const PaymentRows = ({ modes, payments, rules, feeLines, excess, onAmount, onProof }) => {
  const money = useCurrencyFormatter();
  const [cameraFor, setCameraFor] = useState("");
  const missing = missingProofs(payments, rules);

  return (
    <>
      <div className="invoice-pay-rows mb-3">
        {modes.map((mode) => {
          const row = payments.find((payment) => payment.mode_of_payment === mode);
          const amount = parseFloat(row?.amount) || 0;
          const fee = feeLines.find((line) => line.mode_of_payment === mode)?.biaya || 0;
          return (
            <div className="invoice-pay-row-wrap" key={mode}>
              <div className="invoice-pay-row">
                <div className="invoice-pay-row-label">{tData(mode)}</div>
                <div className="invoice-pay-row-field">
                  <CurrencyField
                    className="mb-0"
                    placeholder="0"
                    min={0}
                    value={row?.amount ?? ""}
                    onChange={(value) => onAmount(mode, value === "" ? 0 : value)}
                  />
                </div>
              </div>
              {fee > 0 && (
                <div className="ik-pay-fee">+ biaya {money(fee)} = {money(amount + fee)}</div>
              )}
              {requiresProof(mode, rules) && amount > 0 && (
                <div className="ik-proof">
                  {row[PROOF_FIELD] ? (
                    <>
                      <img className="ik-proof-thumb" src={row[PROOF_FIELD]} alt="Bukti transfer" />
                      <button type="button" className="pos-btn pos-btn-secondary" onClick={() => setCameraFor(mode)}>Ganti foto</button>
                    </>
                  ) : (
                    <button type="button" className="pos-btn pos-btn-primary" onClick={() => setCameraFor(mode)}>📷 Foto Bukti</button>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {missing.length > 0 && (
        <div className="ik-proof-missing">Ambil foto bukti transfer: {missing.join(", ")}</div>
      )}

      {excess > 0 && (
        <div className="ik-proof-missing" role="alert">
          Pembayaran non-tunai melebihi tagihan {money(excess)}. Kembalian hanya bisa dari uang tunai.
        </div>
      )}

      {cameraFor && (
        <ProofCamera modeOfPayment={cameraFor} onUse={(photo) => onProof(cameraFor, photo)} onClose={() => setCameraFor("")} />
      )}
    </>
  );
};

export default PaymentRows;
