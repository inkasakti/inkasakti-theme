import Icon from "../common/Icon";
import { tData, useTranslation } from "../../translation";
import { useEffect, useState, useCallback, useMemo, useRef, memo } from "react";
import { fetchItems, searchItem } from "../../api/Items";
import useVirtualScroll from "../../hooks/VirtualScroll";
import useCartStore from "../../store/cartStore";
import usePOSSessionStore from "../../store/posSessionStore";
import ItemVariantModal from "./ItemVariantModal";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import useIsMobile from "../../hooks/useIsMobile";

// Card = 1:1 photo + a fixed-height text block (name on two lines, then price and quantity).
// Rows are virtualized, so the block height must match .pos-item-body in theme/frappe-ui.css.
const CARD_BODY_HEIGHT = 92;
const CARD_BODY_HEIGHT_MOBILE = 136; // phones stack price over a full-width 40px stepper (touch targets)
const CARD_MIN_WIDTH = 184; // px, drives the responsive column count; wide enough for price + stepper on one line
const GRID_GAP = 12;
const SEARCH_DEBOUNCE_MS = 300;
// Unique-resolution match types: exactly one item, safe to add straight to cart
// without the cashier having to click it (mirrors a physical barcode scanner).
const AUTO_ADD_MATCH_TYPES = new Set(["barcode", "serial_no", "batch_no", "item_code"]);

// ── Memoized card ───────────────────────────────────────────────────────────
// item.stock/item.rate are null until an Opening Entry resolves a warehouse and
// price list (see easy_pos.api.item.get_items) — shown as "—" / no stock badge.
const ItemCard = memo(({ item, qty, inCart, onAdd, onIncrement, onDecrement, money }) => {
  const { __ } = useTranslation();
  const missingPrice = !item.has_variants && !(Number(item.rate) > 0);
  // Prices come from the open shift's POS Profile price list: none before a shift opens.
  const shiftOpen = usePOSSessionStore((s) => Boolean(s.priceList));
  const hasStock = item.stock !== null && item.stock !== undefined;
  const outOfStock = hasStock && item.stock <= 0;
  // One row per unit — "+" would imply bumping an existing row's qty, which
  // addItem/updateItemQty(ByCode) no longer allow for these. Add another unit
  // by clicking/scanning the item again, which appends its own new row.
  const isTracked = !!item.has_serial_no || !!item.has_batch_no;
  const name = tData(item.item_name || item.item_code);
  // Whole rupiah need no ",00" on a small card; amounts with a fraction keep it.
  const price = money(item.rate, undefined, Number.isInteger(Number(item.rate)) ? 0 : undefined);
  return (
    <div
      className={`pos-item-card ${inCart ? "in-cart" : ""} ${outOfStock ? "out-of-stock" : ""}`}
      onClick={() => { if (!outOfStock && !missingPrice) onAdd(item); }}
      aria-disabled={outOfStock || missingPrice}
    >
      <div className="pos-item-media">
        {item.image ? <img src={item.image} alt="" loading="lazy" /> : <Icon name="box-seam" />}
        {(!!item.is_product_bundle || !!item.has_variants) && (
          <span className="pos-item-badge" title={item.has_variants ? __("Has variants") : __("Product Bundle")}>
            <Icon name={item.has_variants ? "sliders" : "boxes"} />
          </span>
        )}
        {hasStock && (
          <span className={`pos-item-stock ${outOfStock ? "out" : ""}`}>
            {outOfStock ? __("Out of stock") : __("{qty} left", { qty: item.stock })}
          </span>
        )}
      </div>

      <div className="pos-item-body">
        <button type="button" className="pos-item-name" dir="auto" disabled={outOfStock || missingPrice}
          onClick={(event) => { event.stopPropagation(); onAdd(item); }} title={name}>
          {name}
        </button>

        <div className="pos-item-foot">
          {item.has_variants ? (
            <span className="pos-item-price muted">{__("Select options")}</span>
          ) : (
            <>
              <span className={`pos-item-price ${missingPrice ? "muted" : ""}`}>
                {missingPrice ? (shiftOpen ? __("No price yet") : __("Open a shift to see prices")) : price}
              </span>
              {!missingPrice && (
                <div className="pos-item-stepper" onClick={(e) => e.stopPropagation()}>
                  {inCart && (
                    <>
                      <button
                        type="button"
                        aria-label={__("Decrease quantity")}
                        disabled={outOfStock}
                        onClick={() => onDecrement(item.item_code)}
                      >
                        <Icon name="minus" />
                      </button>
                      <span aria-live="polite">{qty}</span>
                    </>
                  )}
                  <button
                    type="button"
                    className="add"
                    aria-label={__("Add to cart")}
                    disabled={outOfStock || (inCart && isTracked)}
                    title={inCart && isTracked ? __("Click/scan the item again to add another unit") : undefined}
                    onClick={() => (inCart ? onIncrement(item.item_code) : onAdd(item))}
                  >
                    <Icon name="plus" />
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
});

// ── Main component ─────────────────────────────────────────────────────────
const Items = ({ selectedGroup, searchText = "", onSearchResolved }) => {
  const { __ } = useTranslation();
  const isMobile = useIsMobile();
  const [items, setItems] = useState([]);
  const [itemQty, setItemQty] = useState({});
  const [containerWidth, setContainerWidth] = useState(0);
  // null = not searching (show the active category's items); array = backend
  // search results (scanned barcode/serial/batch/item_code, or a name search).
  const [searchResults, setSearchResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [variantTemplate, setVariantTemplate] = useState(null);
  const containerRef = useRef(null);
  const addItem = useCartStore((s) => s.addItem);
  const cartItems = useCartStore((s) => s.items);
  const updateItemQtyByCode = useCartStore((s) => s.updateItemQtyByCode);
  const removeLastItemByCode = useCartStore((s) => s.removeLastItemByCode);
  const hasOpeningEntry = usePOSSessionStore((s) => s.hasOpeningEntry);
  const openOpeningModal = usePOSSessionStore((s) => s.openOpeningModal);
  const warehouse = usePOSSessionStore((s) => s.warehouse);
  const priceList = usePOSSessionStore((s) => s.priceList);
  const posProfile = usePOSSessionStore((s) => s.posProfile);
  const money = useCurrencyFormatter();
  const currencyPrecision = usePOSSessionStore((s) => s.currencyPrecision);
  const customer = useCartStore((s) => s.customer);

  // Re-fetches once the Opening Entry resolves a warehouse/price list, so items
  // that were showing with no stock/rate pick theirs up without a page reload.
  // Also re-fetches when the cart's customer changes (customer-specific Item
  // Price) or when a POS Profile item_groups restriction narrows the catalog.
  useEffect(() => {
    fetchItems(selectedGroup, warehouse, priceList, customer, posProfile).then(setItems);
  }, [selectedGroup, warehouse, priceList, customer, posProfile]);

  // Debounced backend search — covers item code, name, barcode, serial no and
  // batch no in one call (see easy_pos.api.item.search_item). A scanner types
  // the full code almost instantly, so once it resolves to a single exact
  // match we add it straight to cart instead of making the cashier click it.
  useEffect(() => {
    const query = searchText.trim();
    if (!query) {
      setSearchResults(null);
      setSearching(false);
      return;
    }

    setSearching(true);
    let cancelled = false;
    const handle = setTimeout(async () => {
      const result = await searchItem(query, warehouse, priceList, customer, posProfile);
      if (cancelled || !result) return;

      const scannedOutOfStock =
        AUTO_ADD_MATCH_TYPES.has(result.match_type) &&
        result.items.length === 1 &&
        result.items[0].stock !== null &&
        result.items[0].stock !== undefined &&
        result.items[0].stock <= 0;

      // A resolved template (e.g. an exact item_code match on a variant
      // parent) can't be added directly — it has no rate/stock of its own —
      // so it opens the attribute picker instead of the usual auto-add.
      if (AUTO_ADD_MATCH_TYPES.has(result.match_type) && result.items.length === 1 && result.items[0].has_variants) {
        if (!hasOpeningEntry) {
          openOpeningModal();
        } else {
          setVariantTemplate(result.items[0]);
        }
        setSearchResults(null);
        setSearching(false);
        onSearchResolved?.();
        return;
      }

      if (AUTO_ADD_MATCH_TYPES.has(result.match_type) && result.items.length === 1 && !scannedOutOfStock && Number(result.items[0].rate) > 0) {
        const item = result.items[0];
        if (!hasOpeningEntry) {
          openOpeningModal();
        } else {
          addItem(item.item_code, item.rate, 1, {
            item_name: item.item_name,
            has_serial_no: item.has_serial_no,
            has_batch_no: item.has_batch_no,
            serial_no: item.serial_no ?? "",
            batch_no: item.batch_no ?? "",
            item_tax_template: item.item_tax_template,
            item_tax_rate: item.item_tax_rate,
            is_product_bundle: item.is_product_bundle,
            item_group: item.item_group,
          }, currencyPrecision);
        }
        setSearchResults(null);
        setSearching(false);
        onSearchResolved?.();
        return;
      }

      setSearchResults(result.items);
      setSearching(false);
    }, SEARCH_DEBOUNCE_MS);

    return () => {
      cancelled = true;
      clearTimeout(handle);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  // Track panel width so the grid adapts across tablet/laptop/desktop instead
  // of squeezing a fixed column count into whatever space the Cart leaves it.
  useEffect(() => {
    if (!containerRef.current) return;
    const observer = new ResizeObserver(([entry]) => {
      setContainerWidth(entry.contentRect.width);
    });
    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);

  const columns = useMemo(() => {
    if (!containerWidth) return 4;
    return Math.max(2, Math.min(8, Math.floor((containerWidth + GRID_GAP) / (CARD_MIN_WIDTH + GRID_GAP))));
  }, [containerWidth]);

  // Summed rather than a straight item_code → qty map — a serial/batch
  // tracked item can have several rows for the same item_code (one per
  // scanned unit, see addItem in cartStore), so the card's "N in cart"
  // badge/stepper needs the total across all of them, not just one row's qty.
  const cartQtyByCode = useMemo(() => {
    const map = new Map();
    cartItems.forEach((item) => {
      map.set(item.item_code, (map.get(item.item_code) ?? 0) + item.qty);
    });
    return map;
  }, [cartItems]);
  const cartCodes = useMemo(() => new Set(cartQtyByCode.keys()), [cartQtyByCode]);
  const itemsByCode = useMemo(() => new Map(items.map((it) => [it.item_code, it])), [items]);

  const filteredItems = searchResults !== null ? searchResults : items;

  const addItemToCart = useCallback(
    (item) => {
      if (!hasOpeningEntry) {
        openOpeningModal();
        return;
      }
      if (item.has_variants) {
        setVariantTemplate(item);
        return;
      }
      const qty = itemQty[item.item_code] ?? 1;
      addItem(item.item_code, item.rate, qty, {
        item_name: item.item_name,
        has_serial_no: item.has_serial_no,
        has_batch_no: item.has_batch_no,
        item_tax_template: item.item_tax_template,
        item_tax_rate: item.item_tax_rate,
        is_product_bundle: item.is_product_bundle,
        item_group: item.item_group,
      }, currencyPrecision);
    },
    [itemQty, addItem, hasOpeningEntry, openOpeningModal, currencyPrecision],
  );

  // Resolved-variant Add to Cart from the attribute picker — mirrors
  // addItemToCart's meta shape but the qty comes from the modal's own
  // stepper, not the grid card's (a template card never gets one, see
  // ItemCard above).
  const addVariantToCart = useCallback(
    (variant, qty) => {
      addItem(variant.item_code, variant.rate, qty, {
        item_name: variant.item_name,
        has_serial_no: variant.has_serial_no,
        has_batch_no: variant.has_batch_no,
        item_tax_template: variant.item_tax_template,
        item_tax_rate: variant.item_tax_rate,
        is_product_bundle: variant.is_product_bundle,
        // A variant's own row doesn't carry item_group — it belongs to the
        // same group as its template (variantTemplate, still in scope from
        // the picker this Add came from).
        item_group: variantTemplate?.item_group,
        // Pricing Rules scoped to the template (or its brand) apply to its variants.
        brand: variant.brand ?? variantTemplate?.brand,
        variant_of: variantTemplate?.item_code,
      }, currencyPrecision);
    },
    [addItem, currencyPrecision, variantTemplate],
  );

  // Serial/Batch-tracked items step by whole rows, not qty — "−" drops the
  // most recently added row (its scanned serial/batch no along with it),
  // "+" is disabled on the card itself (see ItemCard) since adding another
  // unit means clicking/scanning the item again to pick its own serial/batch no.
  const handleDecrement = useCallback((item_code) => {
    const meta = itemsByCode.get(item_code);
    if ((meta?.has_serial_no || meta?.has_batch_no) && cartQtyByCode.has(item_code)) {
      removeLastItemByCode(item_code);
      return;
    }
    if (cartQtyByCode.has(item_code)) {
      updateItemQtyByCode(item_code, cartQtyByCode.get(item_code) - 1, currencyPrecision);
      return;
    }
    setItemQty((prev) => ({
      ...prev,
      [item_code]: Math.max((prev[item_code] ?? 1) - 1, 1),
    }));
  }, [itemsByCode, cartQtyByCode, removeLastItemByCode, updateItemQtyByCode, currencyPrecision]);

  const handleIncrement = useCallback((item_code) => {
    if (cartQtyByCode.has(item_code)) {
      updateItemQtyByCode(item_code, cartQtyByCode.get(item_code) + 1, currencyPrecision);
      return;
    }
    setItemQty((prev) => ({
      ...prev,
      [item_code]: (prev[item_code] ?? 1) + 1,
    }));
  }, [cartQtyByCode, updateItemQtyByCode, currencyPrecision]);

  // Chunk flat list → rows of `columns`
  const rows = useMemo(() => {
    const result = [];
    for (let i = 0; i < filteredItems.length; i += columns) {
      result.push(filteredItems.slice(i, i + columns));
    }
    return result;
  }, [filteredItems, columns]);

  // Square photos: a row is as tall as one card is wide, plus the text block and the gap.
  const cardWidth = containerWidth ? (containerWidth - GRID_GAP * (columns - 1)) / columns : CARD_MIN_WIDTH;
  const cardHeight = Math.round(cardWidth) + (isMobile ? CARD_BODY_HEIGHT_MOBILE : CARD_BODY_HEIGHT);
  const rowHeight = cardHeight + GRID_GAP;

  const { visibleRange, totalHeight, onScroll } = useVirtualScroll({
    totalRows: rows.length,
    rowHeight,
    containerRef,
  });

  const visibleRows = rows.slice(visibleRange.start, visibleRange.end + 1);

  return (
    <div
      className="pos-card pos-items-panel"
      style={{ flex: 1, minWidth: 0, height: "100%", display: "flex", flexDirection: "column", minHeight: 0 }}
    >
      <div
        ref={containerRef}
        onScroll={onScroll}
        className="pos-scroll pos-items-scroll"
        style={{ flex: 1, overflowY: "auto", position: "relative", minHeight: 0 }}
      >
        {searching && filteredItems.length === 0 ? (
          <div className="d-flex flex-column align-items-center justify-content-center text-muted gap-2 h-100">
            <Icon name="arrow-repeat" style={{ fontSize: 30, opacity: 0.25 }} />
            <span style={{ fontSize: 13 }}>{__("Searching…")}</span>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="d-flex flex-column align-items-center justify-content-center text-muted gap-2 h-100">
            <Icon name="box-seam" style={{ fontSize: 30, opacity: 0.25 }} />
            <span style={{ fontSize: 13 }}>
              {searchText ? __("No items match your search") : __("No items in this category")}
            </span>
          </div>
        ) : (
        <div style={{ height: totalHeight, position: "relative" }}>
          {visibleRows.map((rowItems, i) => {
            const rowIndex = visibleRange.start + i;
            return (
              <div
                key={rowIndex}
                style={{
                  position: "absolute",
                  top: rowIndex * rowHeight,
                  width: "100%",
                  height: cardHeight,
                  display: "grid",
                  gridTemplateColumns: `repeat(${columns}, 1fr)`,
                  gap: GRID_GAP,
                }}
              >
                {rowItems.map((item) => (
                  <ItemCard
                    key={item.item_code}
                    item={item}
                    qty={cartQtyByCode.get(item.item_code) ?? itemQty[item.item_code] ?? 1}
                    inCart={cartCodes.has(item.item_code)}
                    onAdd={addItemToCart}
                    onIncrement={handleIncrement}
                    onDecrement={handleDecrement}
                    money={money}
                  />
                ))}
              </div>
            );
          })}
        </div>
        )}
      </div>

      {variantTemplate && (
        <ItemVariantModal
          templateItem={variantTemplate}
          onClose={() => setVariantTemplate(null)}
          onAdd={addVariantToCart}
        />
      )}
    </div>
  );
};

export default Items;
