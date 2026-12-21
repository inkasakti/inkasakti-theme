import Icon from "../common/Icon";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { useTranslation } from "../../translation";

// Rincian dan total dari server (quote). Baris modal hanya tampil bila server mengirimnya.
// `quotes` sejajar dengan `specs` (jumlah per spec); total gabungan = jumlah unit_total x qty.
const QuoteSummary = ({ quotes, specs, loading, error }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const qtyOf = (i) => specs[i]?.qty ?? 1;
  const total = quotes.reduce((sum, q, i) => sum + q.unit_total * qtyOf(i), 0);
  const multi = quotes.length > 1;
  const single = quotes.length === 1 && qtyOf(0) > 1;

  return (
    <div className="co-card" aria-live="polite" aria-busy={loading}>
      <h6 className="co-card-title">
        <Icon name="receipt-cutoff" />
        {__("Price breakdown")}
      </h6>
      {error && <div className="alert alert-danger py-2 mb-0">{error}</div>}
      {!quotes.length && !error && (
        <div className="co-empty">
          {loading ? <span className="spinner-border spinner-border-sm" role="status" /> : <Icon name="receipt-cutoff" />}
          <span>{loading ? __("Calculating...") : __("Complete the form to see the price.")}</span>
        </div>
      )}
      {quotes.length > 0 && (
        <div className="co-quotes" style={{ opacity: loading ? 0.6 : 1 }}>
          {quotes.map((quote, i) => (
            <div className="co-quote" key={`${quote.item_code}-${i}`}>
              <div className="co-quote-name">{quote.nama}{qtyOf(i) > 1 && <span> × {qtyOf(i)}</span>}</div>
              {quote.lines.map((l, j) => (
                <div className="co-quote-line" key={j}>
                  <span>{l.label}</span>
                  <span className="co-money">{money(l.amount)}</span>
                </div>
              ))}
              {(multi || single) && (
                <div className="co-quote-line co-quote-sub">
                  <span>{__("Unit total")}</span>
                  <span className="co-money">{money(quote.unit_total)}</span>
                </div>
              )}
              {quote.modal != null && (
                <div className="co-quote-line co-quote-modal">
                  <span>{__("Cost")}</span>
                  <span className="co-money">{money(quote.modal)}</span>
                </div>
              )}
            </div>
          ))}
          <div className="co-total">
            <span>{multi ? __("Estimated total") : __("Total")}</span>
            <strong className="co-money">{money(total)}</strong>
          </div>
        </div>
      )}
    </div>
  );
};

export default QuoteSummary;
