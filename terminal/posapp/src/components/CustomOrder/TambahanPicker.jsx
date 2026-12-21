import Icon from "../common/Icon";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { groupByKelompok } from "../../utils/customOrder";
import { useTranslation } from "../../translation";

const MAX_QTY = 99;

// Tambahan opsional sofa (bantal, meja, ...) per kelompok: harga satuan bahan terpilih + stepper jumlah (0 = tidak ikut).
// `toppings` = { item_code: qty }. Item yang tak tersedia untuk bahan terpilih dinonaktifkan.
const TambahanPicker = ({ items, bahan, toppings, onChange }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const groups = groupByKelompok(items, __("Other"));
  const setQty = (code, qty) => onChange({ ...toppings, [code]: Math.min(MAX_QTY, Math.max(0, qty)) });

  return (
    <div>
      <div className="co-label">{__("Extras (optional)")}</div>
      {groups.map(([kelompok, rows]) => (
        <div key={kelompok} className="co-topping-group" role="group" aria-label={kelompok}>
          <div className="co-topping-title">{kelompok}</div>
          {rows.map((t) => {
            const disabled = !t.bahan_tersedia.includes(bahan);
            const qty = Number(toppings[t.item_code]) || 0;
            const price = t.harga_per_bahan?.[bahan];
            return (
              <div key={t.item_code} className="co-topping" aria-disabled={disabled || undefined}>
                <div className="co-topping-name">
                  {t.item_name}
                  <small>{disabled ? __("Not available for this material") : price != null ? money(price) : "-"}</small>
                </div>
                <div className="co-stepper" role="group" aria-label={t.item_name}>
                  <button type="button" className="co-stepper-btn" aria-label={__("Decrease")} disabled={disabled || qty <= 0} onClick={() => setQty(t.item_code, qty - 1)}>
                    <Icon name="minus" />
                  </button>
                  <output className="co-stepper-qty" aria-live="polite">{disabled ? 0 : qty}</output>
                  <button type="button" className="co-stepper-btn" aria-label={__("Increase")} disabled={disabled || qty >= MAX_QTY} onClick={() => setQty(t.item_code, qty + 1)}>
                    <Icon name="plus" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
};

export default TambahanPicker;
