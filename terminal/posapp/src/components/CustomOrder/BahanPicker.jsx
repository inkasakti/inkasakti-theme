import { useState } from "react";
import { bahanTabs } from "../../utils/customOrder";
import { useTranslation } from "../../translation";

// Tab Kain/Kulit, lalu bahan, lalu warna. Yang `disabled` memakai aria-disabled (tidak bisa diklik/di-hover).
const BahanPicker = ({ bahan, tersedia, value, warna, onChange }) => {
  const { __ } = useTranslation();
  const tabs = bahanTabs(bahan, tersedia);
  const current = bahan.find((b) => b.item_code === value);
  const [picked, setPicked] = useState(null);
  const grup = picked ?? current?.grup ?? tabs.find((t) => !t.disabled)?.grup ?? "Kain";
  const tab = tabs.find((t) => t.grup === grup);
  const guard = (disabled, fn) => () => !disabled && fn();

  return (
    <div>
      <div className="co-label" id="co-bahan-label">{__("Material")}</div>
      <div className="co-chips" role="tablist" aria-labelledby="co-bahan-label">
        {tabs.map((t) => (
          <button
            key={t.grup}
            type="button"
            role="tab"
            className="co-chip"
            aria-selected={t.grup === grup}
            aria-disabled={t.disabled || undefined}
            tabIndex={t.disabled ? -1 : 0}
            onClick={guard(t.disabled, () => setPicked(t.grup))}
          >
            {t.grup === "Kain" ? __("Fabric") : __("Leather")}
          </button>
        ))}
      </div>
      <div className="co-chips mt-2" role="group" aria-label={__("Material")}>
        {tab.items.map((b) => (
          <button
            key={b.item_code}
            type="button"
            className="co-chip"
            aria-pressed={b.item_code === value}
            aria-disabled={b.disabled || undefined}
            tabIndex={b.disabled ? -1 : 0}
            onClick={guard(b.disabled, () => onChange({ bahan: b.item_code, warna: "" }))}
          >
            {b.item_name}
          </button>
        ))}
      </div>
      {current?.warna?.length > 0 && (
        <>
          <div className="co-label mt-3">{__("Colour")}</div>
          <div className="co-chips" role="group" aria-label={__("Colour")}>
            {current.warna.map((w) => (
              <button
                key={w.item_code}
                type="button"
                className="co-chip"
                aria-pressed={w.colour === warna}
                onClick={() => onChange({ bahan: current.item_code, warna: w.colour })}
              >
                {w.colour}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

export default BahanPicker;
