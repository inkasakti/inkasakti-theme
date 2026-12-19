import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { PageHeader, LinkField, Modal, ErrorAlert } from "../components/common";
import SpecForm from "../components/CustomOrder/SpecForm";
import QuoteSummary from "../components/CustomOrder/QuoteSummary";
import "../components/CustomOrder/style.css";
import { getCatalog, quote as fetchQuote, saveDraft, listDrafts, loadDraft } from "../api/CustomOrder";
import { specsFromForm, cartLineFromQuote, cartCustomerAction } from "../utils/customOrder";
import { getServerMessage } from "../utils/serverError";
import useCartStore from "../store/cartStore";
import usePOSSessionStore from "../store/posSessionStore";
import useConnectivityStore from "../engine/connectivity";
import { genOfflineId } from "../engine/outbox";
import useCurrencyFormatter from "../hooks/useCurrencyFormatter";
import { toastSuccess, toastError } from "../store/toastStore";
import { useTranslation } from "../translation";

const QUOTE_DEBOUNCE_MS = 300;
const EMPTY_FORM = {
  kategori: "Sofa", model: "", bahan: "", warna: "",
  sets: "", tunggal: 0, lebar: "", laci: 0, kolam: false, bongkar_pasang: false, qty: 1,
  kain: "", twin: false, dipan: "", sandaran_kayu: false, kancing: false, single_bed_knitting: false, item: "",
};

const errorText = (error, fallback) => getServerMessage(error) || fallback;

const CustomOrderPage = () => {
  const { __ } = useTranslation();
  const navigate = useNavigate();
  const isOnline = useConnectivityStore((s) => s.isOnline);
  const addCustomLine = useCartStore((s) => s.addCustomLine);
  const precision = usePOSSessionStore((s) => s.currencyPrecision);
  const walkInCustomer = usePOSSessionStore((s) => s.walkInCustomer);
  const money = useCurrencyFormatter();

  const [form, setForm] = useState(EMPTY_FORM);
  const [catalog, setCatalog] = useState(null);
  const [error, setError] = useState("");
  const [quotes, setQuotes] = useState([]);
  const [quoteError, setQuoteError] = useState("");
  const [loading, setLoading] = useState(false);
  const [lines, setLines] = useState([]);
  const [customer, setCustomer] = useState({ name: "", label: "" });
  const [quotation, setQuotation] = useState("");
  const [drafts, setDrafts] = useState(null);

  useEffect(() => {
    if (!isOnline) return;
    let stale = false;
    getCatalog(form.kategori)
      .then((data) => !stale && setCatalog(data))
      .catch((e) => !stale && setError(errorText(e, __("Failed to load catalog"))));
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form.kategori, isOnline]);

  // Spesifikasi untuk server (0-2); kosong bila belum lengkap. Harga tidak dihitung di sini.
  const { specs, setsError } = useMemo(() => specsFromForm(form, catalog), [catalog, form]);

  const requestId = useRef(0);
  useEffect(() => {
    const id = ++requestId.current;
    setQuotes([]);
    setQuoteError("");
    if (!specs.length || !isOnline) {
      setLoading(false);
      return;
    }
    setLoading(true);
    const timer = setTimeout(() => {
      Promise.all(specs.map(fetchQuote))
        .then((results) => id === requestId.current && setQuotes(results))
        .catch((e) => id === requestId.current && setQuoteError(errorText(e, __("Failed to calculate price"))))
        .finally(() => id === requestId.current && setLoading(false));
    }, QUOTE_DEBOUNCE_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [specs, isOnline]);

  const onKategori = (kategori) => {
    setCatalog(null);
    setForm({ ...EMPTY_FORM, kategori });
  };

  const addLine = () => {
    if (quotes.length !== specs.length) return;
    setLines((prev) => [
      ...prev,
      ...quotes.map((quote, i) => {
        // Dipan menyimpan springbed pasangannya (untuk produksi); server menghitung ulang dari spec.
        const spec = specs[i].kategori === "Dipan Springbed" ? { ...specs[i], springbed: quotes[0].item_code } : specs[i];
        return { id: genOfflineId(), name: quote.nama, spec, qty: spec.qty, quote };
      }),
    ]);
  };

  const run = async (fn, failure) => {
    setError("");
    try {
      await fn();
    } catch (e) {
      const message = errorText(e, failure);
      setError(message);
      toastError(message);
    }
  };

  const onSaveDraft = () =>
    run(async () => {
      const name = await saveDraft(lines.map((l) => ({ spec: l.spec, qty: l.qty })), customer.name, quotation || null);
      setQuotation(name);
      toastSuccess(__("Draft saved: {name}", { name }));
    }, __("Failed to save draft"));

  const onOpenDrafts = () => run(async () => setDrafts(await listDrafts()), __("Failed to load drafts"));

  const onLoadDraft = (draft) =>
    run(async () => {
      const data = await loadDraft(draft.name);
      const loaded = await Promise.all(
        data.lines.map(async ({ spec: s, qty }) => {
          const result = await fetchQuote({ ...s, qty });
          return { id: genOfflineId(), name: result.nama, spec: { ...s, qty }, qty, quote: result };
        })
      );
      setLines(loaded);
      setCustomer({ name: data.customer, label: data.customer });
      setQuotation(draft.name);
      setDrafts(null);
    }, __("Failed to load draft"));

  const onToCart = () => {
    const { customer: cartCustomer, setCustomer: setCartCustomer } = useCartStore.getState();
    const action = cartCustomerAction(cartCustomer, customer.name, walkInCustomer);
    if (action === "conflict") {
      toastError(__("The cart already has another customer. Clear the cart customer first."));
      return;
    }
    if (action === "set") setCartCustomer(customer.name, customer.label);
    lines.forEach((l) => {
      const line = cartLineFromQuote({ ...l.quote, item_name: l.name }, l.qty);
      addCustomLine({ ...line, meta: { ...line.meta, quotation } }, precision);
    });
    navigate("/posapp/terminal");
  };

  const offline = !isOnline;
  return (
    <div>
      <PageHeader title={__("Custom")} />
      {offline && <ErrorAlert variant="warning" message={__("Custom orders need an internet connection.")} />}
      <ErrorAlert message={error} />
      <div className="co-page">
        <fieldset className="co-fieldset" disabled={offline}>
          <SpecForm catalog={catalog} form={form} setForm={setForm} onKategori={onKategori} setsError={setsError} />
        </fieldset>

        <div className="co-fieldset">
          {(quotes.length ? quotes : [null]).map((quote, i) => (
            <QuoteSummary key={quote?.item_code ?? i} quote={quote} qty={specs[0]?.qty ?? 1} loading={loading} error={i === 0 ? quoteError : ""} />
          ))}
          <button type="button" className="pos-btn pos-btn-secondary" disabled={offline || !quotes.length} onClick={addLine}>
            {__("Add to order details")}
          </button>

          <div className="co-card">
            <h6>{__("Order details")}</h6>
            {lines.length === 0 && <div className="text-muted">{__("No custom products yet.")}</div>}
            <div className="co-lines">
              {lines.map((l) => (
                <div className="co-line" key={l.id}>
                  <div className="co-line-name">
                    {l.name}
                    <small>{l.quote.spesifikasi?.konfigurasi} × {l.qty} · {money(l.quote.unit_total * l.qty)}</small>
                  </div>
                  <button type="button" className="pos-btn pos-btn-secondary" aria-label={__("Remove")} onClick={() => setLines((p) => p.filter((x) => x.id !== l.id))}>
                    ✕
                  </button>
                </div>
              ))}
            </div>
            <LinkField
              label={__("Customer")}
              doctype="Customer"
              value={customer.name}
              displayValue={customer.label}
              placeholder={__("Search customer...")}
              disabled={offline}
              onChange={(value, option) => setCustomer({ name: value ?? "", label: option?.description || option?.value || "" })}
            />
            <div className="co-actions">
              <button type="button" className="pos-btn pos-btn-secondary" disabled={offline || !lines.length || !customer.name} onClick={onSaveDraft}>
                {__("Save draft")}
              </button>
              <button type="button" className="pos-btn pos-btn-secondary" disabled={offline} onClick={onOpenDrafts}>
                {__("Load draft")}
              </button>
              <button type="button" className="pos-btn pos-btn-primary" disabled={offline || !lines.length} onClick={onToCart}>
                {__("Add to cart")}
              </button>
            </div>
          </div>
        </div>
      </div>

      <Modal open={!!drafts} onClose={() => setDrafts(null)} title={__("Load draft")}>
        {drafts?.length === 0 && <div className="text-muted">{__("No drafts.")}</div>}
        <div className="co-lines">
          {drafts?.map((d) => (
            <button key={d.name} type="button" className="co-chip text-start" onClick={() => onLoadDraft(d)}>
              {d.name} · {d.customer} · {money(d.grand_total)}
            </button>
          ))}
        </div>
      </Modal>
    </div>
  );
};

export default CustomOrderPage;
