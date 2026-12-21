import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import Icon from "../components/common/Icon";
import { DateField, ErrorAlert, Pagination, SelectField, StatTile } from "../components/common";
import SettleModal from "../components/Receipt/SettleModal";
import CustomDpPayModal from "../components/Receivables/CustomDpPayModal";
import "../components/Receivables/style.css";
import { fetchReceivables } from "../api/Receivables";
import { dueDateState, dueDays, paymentProgressPct } from "../utils/receivables";
import { formatDate } from "../utils/format";
import { getServerMessage } from "../utils/serverError";
import useCurrencyFormatter from "../hooks/useCurrencyFormatter";
import useConnectivityStore from "../engine/connectivity";
import usePOSSessionStore from "../store/posSessionStore";
import { toastSuccess, toastWarning } from "../store/toastStore";
import { _t, useTranslation } from "../translation";

const PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 300;
const MAX_ITEMS_SHOWN = 2;

const STATUS_OPTIONS = [
  { label: _t("Unpaid"), value: "unpaid" },
  { label: _t("Paid"), value: "paid" },
  { label: _t("All"), value: "all" },
];

const SORT_OPTIONS = [
  { label: _t("Nearest due date"), value: "due_asc" },
  { label: _t("Farthest due date"), value: "due_desc" },
  { label: _t("Largest balance"), value: "amount_desc" },
  { label: _t("Smallest balance"), value: "amount_asc" },
  { label: _t("Newest"), value: "date_desc" },
];

const DEFAULTS = { status: "unpaid", overdueOnly: false, dueFrom: "", dueTo: "", sort: "due_asc" };

// Hari ini menurut jam perangkat (bukan UTC) supaya jatuh tempo tidak bergeser di pagi hari WIB.
const todayIso = () => new Date().toLocaleDateString("en-CA");

const Chip = ({ active, danger, onClick, children }) => (
  <button type="button" className={`pos-chip${active ? " active" : ""}${danger && !active ? " danger" : ""}`} aria-pressed={active} onClick={onClick}>
    {children}
  </button>
);

const DuePill = ({ state, days }) => {
  const { __ } = useTranslation();
  if (state === "paid") return <span className="pos-badge pos-badge-paid">{__("Paid")}</span>;
  if (state === "overdue") {
    return <span className="pos-badge pos-badge-overdue">{days === -1 ? __("1 day overdue") : __("{n} days overdue", { n: -days })}</span>;
  }
  if (state === "due_soon") {
    return <span className="pos-badge pos-badge-unpaid">{days === 0 ? __("Due today") : days === 1 ? __("Due tomorrow") : __("Due in {n} days", { n: days })}</span>;
  }
  return null;
};

const ReceivableRow = ({ row, index, tab, today, money, busy, onSettle, onPayDp, onReceipt, onDetails }) => {
  const { __ } = useTranslation();
  const isCustom = tab === "custom";
  const open = row.remaining > 0;
  const total = row.grand_total;
  const paid = isCustom ? row.dp_paid : row.paid_amount;
  const due = row.due_date;
  const state = dueDateState(due, today, open);
  const days = dueDays(due, today);
  const pct = paymentProgressPct(paid, total);
  const items = row.items_summary ?? [];
  const name = row.customer_name || row.customer;

  return (
    <li className={`pos-card rc-row${state === "overdue" ? " is-overdue" : ""}`}>
      <span className="rc-idx" aria-hidden="true">{index}</span>

      <div className="rc-main">
        <div className="rc-name" title={name}>{name}</div>
        <div className="rc-code">{row.name}</div>
        <div className="rc-due">
          {due ? <span>{__("Due: {date}", { date: formatDate(due) })}</span> : <span>{__("No due date")}</span>}
          <DuePill state={state} days={days} />
        </div>
        {isCustom && items.length > 0 && (
          <ul className="rc-items">
            {items.slice(0, MAX_ITEMS_SHOWN).map((item, i) => (
              <li key={`${item.item_code}-${i}`}>
                <span className="rc-item-name">{item.item_name || item.item_code} × {item.qty}</span>
                {[item.konfigurasi, item.warna, item.ukuran].filter(Boolean).length > 0 && (
                  <span className="rc-item-spec">{[item.konfigurasi, item.warna, item.ukuran].filter(Boolean).join(" · ")}</span>
                )}
              </li>
            ))}
            {items.length > MAX_ITEMS_SHOWN && <li className="rc-item-more">{__("+{n} more", { n: items.length - MAX_ITEMS_SHOWN })}</li>}
          </ul>
        )}
      </div>

      <div className="rc-progress">
        <div className="rc-progress-text">
          <span>{isCustom ? __("DP {paid} of {total}", { paid: money(paid, row.currency), total: money(total, row.currency) }) : __("Paid {paid} of {total}", { paid: money(paid, row.currency), total: money(total, row.currency) })}</span>
          <span>{pct}%</span>
        </div>
        <div className="pos-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={__("Payment progress")}>
          <div className={`pos-progress-fill${pct === 100 ? " is-done" : ""}`} style={{ width: `${pct}%` }} />
        </div>
      </div>

      <div className="rc-amount">
        <small>{open ? __("Remaining") : __("Total")}</small>
        <strong>{money(open ? row.remaining : total, row.currency)}</strong>
      </div>

      <div className="rc-actions">
        {!isCustom && row.can_settle && (
          <button type="button" className="pos-btn pos-btn-primary" disabled={busy} onClick={() => onSettle(row.name)}>
            <Icon name="wallet2" style={{ fontSize: 14 }} /> {__("Settle")}
          </button>
        )}
        {isCustom && row.can_pay_dp && (
          <button type="button" className="pos-btn pos-btn-primary" disabled={busy} onClick={() => onPayDp(row.name)}>
            <Icon name="wallet2" style={{ fontSize: 14 }} /> {__("Pay DP")}
          </button>
        )}
        {!isCustom && (
          <>
            <button type="button" className="pos-btn pos-btn-secondary" onClick={() => onReceipt(row.name)}>
              <Icon name="printer" style={{ fontSize: 14 }} /> {__("Receipt")}
            </button>
            <button type="button" className="pos-btn pos-btn-secondary" onClick={() => onDetails(row.name)}>
              {__("Details")}
            </button>
          </>
        )}
      </div>
    </li>
  );
};

const ReceivablesPage = () => {
  const { __ } = useTranslation();
  const navigate = useNavigate();
  const { setTopbar } = useOutletContext();
  const isOnline = useConnectivityStore((s) => s.isOnline);
  const hasOpeningEntry = usePOSSessionStore((s) => s.hasOpeningEntry);
  const openOpeningModal = usePOSSessionStore((s) => s.openOpeningModal);

  const [tab, setTab] = useState("invoice");
  const [filters, setFilters] = useState(DEFAULTS);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [settleName, setSettleName] = useState("");
  const [dpName, setDpName] = useState("");

  const rows = data?.rows ?? [];
  const summary = data?.summary;
  const money = useCurrencyFormatter([data?.currency, ...rows.map((r) => r.currency)]);
  const summaryMoney = (value) => money(value, data?.currency);
  const today = todayIso();

  useEffect(() => {
    setTopbar({
      title: _t("Receivables"),
      searchValue: search,
      onSearchChange: (value) => {
        setPage(0);
        setSearch(value);
      },
      searchPlaceholder: _t("Search customer or document..."),
    });
  }, [setTopbar, search]);

  const params = useMemo(
    () => ({
      tab,
      status: filters.status,
      search: search.trim(),
      due_from: filters.dueFrom,
      due_to: filters.dueTo,
      overdue_only: filters.overdueOnly ? 1 : 0,
      sort: filters.sort,
      limit_start: page * PAGE_SIZE,
      limit_page_length: PAGE_SIZE,
    }),
    [tab, filters, search, page],
  );

  useEffect(() => {
    if (!isOnline) {
      setLoading(false);
      return;
    }
    let stale = false;
    setLoading(true);
    setError("");
    const timer = setTimeout(() => {
      fetchReceivables(params)
        .then((result) => !stale && setData(result))
        .catch((err) => !stale && setError(getServerMessage(err) || __("Could not load receivables.")))
        .finally(() => !stale && setLoading(false));
    }, SEARCH_DEBOUNCE_MS);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params, isOnline, reloadKey]);

  const totalCount = data?.total_count ?? 0;
  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));

  // Setelah pelunasan, halaman terakhir bisa kosong: mundur satu halaman.
  useEffect(() => {
    if (!loading && page > 0 && page >= totalPages) setPage(totalPages - 1);
  }, [loading, page, totalPages]);

  const hasActiveFilters = Object.keys(DEFAULTS).some((key) => filters[key] !== DEFAULTS[key]) || search !== "";
  const setFilter = (patch) => {
    setPage(0);
    setFilters((prev) => ({ ...prev, ...patch }));
  };
  const clearFilters = () => {
    setPage(0);
    setFilters(DEFAULTS);
    setSearch("");
  };
  const reload = () => setReloadKey((n) => n + 1);

  // Pelunasan butuh shift terbuka; dialog shift ada di halaman Terminal (sama seperti tombol "Open till").
  const requireShift = (next) => {
    if (!hasOpeningEntry) {
      toastWarning(__("Open a shift first to take payments."));
      navigate("/posapp/terminal");
      openOpeningModal();
      return;
    }
    next();
  };

  const onSettled = ({ change }) => {
    setSettleName("");
    toastSuccess(change > 0 ? __("Settlement saved. Change {amount}.", { amount: money(change) }) : __("Settlement saved."));
    reload();
  };

  const onDpPaid = (result) => {
    setDpName("");
    toastSuccess(result?.remaining > 0 ? __("DP saved. Remaining {amount}.", { amount: money(result.remaining) }) : __("DP saved. Order is fully paid."));
    reload();
  };

  const switchTab = (next) => {
    if (next === tab) return;
    setPage(0);
    setData((prev) => (prev ? { ...prev, rows: [], total_count: 0 } : null));
    setTab(next);
  };

  const overdueCount = (summary?.invoice_overdue_count ?? 0) + (summary?.custom_overdue_count ?? 0);
  const showSkeleton = loading && rows.length === 0;
  const empty = !loading && !error && isOnline && rows.length === 0;

  return (
    <div className="rc-page px-3 px-md-4 py-3 py-md-4">
      {!isOnline && <ErrorAlert variant="warning" message={__("Receivables need an internet connection.")} className="mb-0" />}

      <section className="rc-kpi" aria-label={__("Receivables summary")}>
        <div className="pos-card rc-hero">
          <span className="rc-hero-label">{__("Total remaining")}</span>
          <span className="rc-hero-value">{summary ? summaryMoney(summary.total_remaining) : "—"}</span>
          <span className="rc-hero-sub">
            {summary
              ? __("Invoices {invoice} · Custom DP {custom}", { invoice: summaryMoney(summary.invoice_outstanding), custom: summaryMoney(summary.custom_remaining) })
              : ""}
          </span>
        </div>
        <div className="rc-tiles">
          <StatTile icon="bi-receipt" accent="neutral" label={__("Open transactions")} value={summary?.total_count ?? "—"} />
          <StatTile icon="bi-wallet2" accent="primary" label={__("Invoice receivables")} value={summary ? summaryMoney(summary.invoice_outstanding) : "—"} />
          <StatTile icon="bi-exclamation-circle" accent={overdueCount > 0 ? "danger" : "neutral"} label={__("Overdue")} value={summary ? overdueCount : "—"} />
        </div>
      </section>

      <div className="rc-tabs" role="tablist" aria-label={__("Receivable type")}>
        <button type="button" role="tab" className="rc-tab" aria-selected={tab === "invoice"} onClick={() => switchTab("invoice")}>
          {__("Invoice receivables")}
          <span className="rc-tab-count">{summary?.invoice_count ?? 0}</span>
        </button>
        <button type="button" role="tab" className="rc-tab" aria-selected={tab === "custom"} onClick={() => switchTab("custom")}>
          {__("Custom DP pending")}
          <span className="rc-tab-count">{summary?.custom_count ?? 0}</span>
        </button>
      </div>

      <div className="rc-filters">
        <div className="rc-chips" role="group" aria-label={__("Payment status")}>
          {STATUS_OPTIONS.map((option) => (
            <Chip key={option.value} active={filters.status === option.value} onClick={() => setFilter({ status: option.value })}>
              {__(option.label)}
            </Chip>
          ))}
          <Chip active={filters.overdueOnly} danger onClick={() => setFilter({ overdueOnly: !filters.overdueOnly })}>
            {__("Overdue only")}
          </Chip>
        </div>
        <div className="rc-field-date">
          <DateField label={__("Due from")} value={filters.dueFrom} onChange={(value) => setFilter({ dueFrom: value })} />
        </div>
        <div className="rc-field-date">
          <DateField label={__("Due to")} value={filters.dueTo} onChange={(value) => setFilter({ dueTo: value })} />
        </div>
        <div className="rc-field-sort">
          <SelectField label={__("Sort")} value={filters.sort} onChange={(value) => setFilter({ sort: value })} options={SORT_OPTIONS} />
        </div>
        {hasActiveFilters && (
          <button type="button" className="pos-btn pos-btn-secondary" onClick={clearFilters}>
            {__("Clear filters")}
          </button>
        )}
      </div>

      <ErrorAlert message={error}>
        <button type="button" className="pos-btn pos-btn-secondary" style={{ height: 32 }} onClick={reload}>
          {__("Retry")}
        </button>
      </ErrorAlert>

      <div role="tabpanel" aria-busy={loading}>
        {showSkeleton && isOnline && !error && (
          <div className="rc-list" role="status" aria-label={__("Loading...")}>
            {[0, 1, 2, 3, 4].map((i) => <div key={i} className="rc-skeleton" />)}
          </div>
        )}

        {rows.length > 0 && (
          <ol className="rc-list" style={loading ? { opacity: 0.6 } : undefined}>
            {rows.map((row, i) => (
              <ReceivableRow
                key={row.name}
                row={row}
                index={page * PAGE_SIZE + i + 1}
                tab={tab}
                today={today}
                money={money}
                busy={!isOnline}
                onSettle={(name) => requireShift(() => setSettleName(name))}
                onPayDp={(name) => requireShift(() => setDpName(name))}
                onReceipt={(name) => navigate(`/posapp/invoices/${encodeURIComponent(name)}/receipt`)}
                onDetails={(name) => navigate(`/posapp/invoices/${encodeURIComponent(name)}`)}
              />
            ))}
          </ol>
        )}

        {empty && (
          <div className="pos-card rc-empty">
            <Icon name={hasActiveFilters ? "search" : "check-circle"} />
            <strong>{hasActiveFilters ? __("No receivables match these filters.") : tab === "custom" ? __("No custom orders are waiting for payment.") : __("No open receivables.")}</strong>
            {hasActiveFilters ? (
              <button type="button" className="pos-btn pos-btn-secondary" onClick={clearFilters}>
                {__("Clear filters")}
              </button>
            ) : tab === "custom" ? (
              <Link to="/posapp/custom" className="pos-btn pos-btn-primary">
                {__("New custom order")}
              </Link>
            ) : (
              <span>{__("Every invoice is settled.")}</span>
            )}
          </div>
        )}
      </div>

      {totalCount > PAGE_SIZE && (
        <Pagination page={page} totalPages={totalPages} onPrev={() => setPage((p) => Math.max(0, p - 1))} onNext={() => setPage((p) => p + 1)} />
      )}

      {settleName && <SettleModal name={settleName} onClose={() => setSettleName("")} onDone={onSettled} />}
      {dpName && <CustomDpPayModal salesOrder={dpName} onClose={() => setDpName("")} onDone={onDpPaid} />}
    </div>
  );
};

export default ReceivablesPage;
