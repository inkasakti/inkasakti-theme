import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { useTranslation } from "../../translation";

// Rincian dan total dari server (quote). Baris modal hanya tampil bila server mengirimnya.
const QuoteSummary = ({ quote, qty, loading, error }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  return (
    <div className="co-card" aria-live="polite" aria-busy={loading}>
      <h6>{quote?.nama ?? __("Price breakdown")}</h6>
      {error && <div className="alert alert-danger py-2 mb-0">{error}</div>}
      {!quote && !error && <div className="text-muted">{loading ? __("Calculating...") : __("Complete the form to see the price.")}</div>}
      {quote && (
        <div style={{ opacity: loading ? 0.6 : 1 }}>
          {quote.lines.map((l, i) => (
            <div className="co-quote-line" key={i}>
              <span>{l.label}</span>
              <span>{money(l.amount)}</span>
            </div>
          ))}
          <div className="co-quote-line co-quote-total mt-2">
            <span>{qty > 1 ? __("Unit total") : __("Total")}</span>
            <span>{money(quote.unit_total)}</span>
          </div>
          {quote.modal != null && (
            <div className="co-quote-line co-quote-modal mt-2">
              <span>{__("Cost")}</span>
              <span>{money(quote.modal)}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default QuoteSummary;
