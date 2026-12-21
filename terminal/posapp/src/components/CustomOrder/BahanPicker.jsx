import { useState } from "react";
import { TextField } from "../common";
import { bahanTabs } from "../../utils/customOrder";
import { useTranslation } from "../../translation";

const COLOUR_SEARCH_MIN = 12;

// Warna bahan; di atas COLOUR_SEARCH_MIN warna: kolom cari + grid ringkas yang bisa digulir.
const ColourPicker = ({ warna, value, onPick }) => {
  const { __ } = useTranslation();
  const [query, setQuery] = useState("");
  const many = warna.length > COLOUR_SEARCH_MIN;
  const needle = query.trim().toLowerCase();
  const shown = needle ? warna.filter((w) => w.colour.toLowerCase().includes(needle)) : warna;
  return (
    <>
      <div className="co-label mt-3">{__("Colour")}</div>
      {many && <TextField icon="search" value={query} onChange={setQuery} placeholder={__("Search colour...")} aria-label={__("Search colour...")} />}
      <div className={`co-chips${many ? " co-chips-scroll" : ""}`} role="group" aria-label={__("Colour")}>
        {shown.map((w) => (
          <button key={w.item_code} type="button" className="co-chip" aria-pressed={w.colour === value} onClick={() => onPick(w.colour)}>
            {w.colour}
          </button>
        ))}
        {many && shown.length === 0 && <div className="co-hint">{__("No colour found")}</div>}
      </div>
    </>
  );
};

// Tab Kain/Kulit, lalu bahan, lalu warna. Yang `disabled` memakai aria-disabled (tidak bisa diklik/di-hover).
const BahanPicker = ({ bahan, tersedia, value, warna, onChange }) => {
  const { __ } = useTranslation();
  const tabs = bahanTabs(bahan, tersedia);
  const current = bahan.find((b) => b.item_code === value);
  const [picked, setPicked] = useState(null);
  // Tab pilihan yang kini nonaktif (ganti model) tidak boleh tetap terpilih.
  const activePicked = tabs.find((t) => t.grup === picked && !t.disabled)?.grup ?? null;
  const grup = activePicked ?? current?.grup ?? tabs.find((t) => !t.disabled)?.grup ?? "Kain";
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
        <ColourPicker key={current.item_code} warna={current.warna} value={warna} onPick={(colour) => onChange({ bahan: current.item_code, warna: colour })} />
      )}
    </div>
  );
};

export default BahanPicker;
