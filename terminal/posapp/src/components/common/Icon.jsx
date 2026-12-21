// Frappe's own Lucide sprite (shipped with Frappe v16), so the POS loads no icon font of its own.
// The service worker caches it for offline use (vite.config.js).
const SPRITE = "/assets/frappe/icons/lucide/icons.svg";

// Icon names used across the POS (Bootstrap Icons names, kept so call sites read the same) -> Lucide symbol.
// A name missing here is used as a Lucide name as is.
const LUCIDE = {
  "arrow-repeat": "refresh-cw",
  "arrow-return-left": "undo-2",
  "bar-chart": "chart-column",
  "bar-chart-line": "chart-line",
  basket: "shopping-basket",
  "box-arrow-right": "log-out",
  "box-seam": "package",
  calendar3: "calendar",
  "cart-x": "shopping-cart",
  cart3: "shopping-cart",
  "cash-coin": "coins",
  "cash-stack": "banknote",
  "check-circle": "circle-check",
  "check-circle-fill": "circle-check",
  "check-lg": "check",
  check2: "check",
  "clock-history": "history",
  "cloud-slash": "cloud-off",
  "credit-card-2-front": "credit-card",
  "cup-hot": "coffee",
  display: "monitor",
  easel2: "presentation",
  "exclamation-circle": "circle-alert",
  "exclamation-triangle-fill": "triangle-alert",
  "eye-slash": "eye-off",
  "folder2-open": "folder-open",
  gear: "settings",
  "gift-fill": "gift",
  "graph-up-arrow": "trending-up",
  grid: "layout-grid",
  "info-circle": "info",
  "info-circle-fill": "info",
  "list-ul": "list",
  "moon-stars": "moon",
  people: "users",
  person: "user",
  rulers: "ruler",
  "person-plus": "user-plus",
  "pie-chart": "chart-pie",
  "plus-lg": "plus",
  "receipt-cutoff": "receipt-text",
  save2: "save",
  shop: "store",
  "shop-window": "store",
  sliders: "sliders-horizontal",
  "tag-fill": "tag",
  translate: "languages",
  trash: "trash-2",
  trash3: "trash-2",
  "upc-scan": "scan-barcode",
  wallet2: "wallet",
  "x-circle": "circle-x",
  "x-circle-fill": "circle-x",
  "x-lg": "x",
};

// `name` may carry the old "bi-" prefix (icon props passed around as strings).
// Rendered inside an <i> so existing `.foo i { font-size; color }` rules still size and colour it.
const Icon = ({ name, className = "", ...rest }) => {
  const key = String(name || "").replace(/^bi-/, "");
  return (
    <i className={`pos-icon pos-icon-${key} ${className}`.trim()} aria-hidden="true" {...rest}>
      <svg width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <use href={`${SPRITE}#icon-${LUCIDE[key] ?? key}`} />
      </svg>
    </i>
  );
};

export default Icon;
