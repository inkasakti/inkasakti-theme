import { useState } from "react";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { useTranslation } from "../../translation";

// Kasur: tab kelas (nonaktif bila tak ada harga), lalu kartu item `ukuran · kode · harga`; item tanpa harga nonaktif.
const KasurForm = ({ catalog, form, set }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const [picked, setPicked] = useState(null);
  const current = catalog.kelas.find((k) => k.items.some((i) => i.item_code === form.item));
  const kelas = catalog.kelas.find((k) => k.kelas === (picked ?? current?.kelas)) ?? catalog.kelas.find((k) => k.aktif);

  return (
    <>
      <div>
        <div className="co-label" id="co-kelas-label">{__("Class")}</div>
        <div className="co-chips" role="tablist" aria-labelledby="co-kelas-label">
          {catalog.kelas.map((k) => (
            <button
              key={k.kelas}
              type="button"
              role="tab"
              className="co-chip"
              aria-selected={k.kelas === kelas?.kelas}
              aria-disabled={!k.aktif || undefined}
              tabIndex={k.aktif ? 0 : -1}
              onClick={() => {
                if (!k.aktif) return;
                setPicked(k.kelas);
                set({ item: "" });
              }}
            >
              {k.kelas}
              {!k.aktif && <span className="co-soon">{__("Soon")}</span>}
            </button>
          ))}
        </div>
      </div>

      {kelas?.aktif && (
        <div>
          <div className="co-label">{__("Size")}</div>
          <div className="co-chips" role="group" aria-label={__("Size")}>
            {kelas.items.map((i) => (
              <button
                key={i.item_code}
                type="button"
                className="co-chip"
                aria-pressed={i.item_code === form.item}
                aria-disabled={!i.harga || undefined}
                tabIndex={i.harga ? 0 : -1}
                onClick={() => i.harga && set({ item: i.item_code })}
              >
                {i.ukuran} · {i.item_code} · {i.harga ? money(i.harga) : "-"}
              </button>
            ))}
          </div>
        </div>
      )}
    </>
  );
};

export default KasurForm;
