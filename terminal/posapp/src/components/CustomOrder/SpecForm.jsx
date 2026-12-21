import { useState } from "react";
import { TextField, NumberField, CheckboxField, ErrorAlert } from "../common";
import Icon from "../common/Icon";
import BahanPicker from "./BahanPicker";
import SpringbedForm from "./SpringbedForm";
import KasurForm from "./KasurForm";
import TambahanPicker from "./TambahanPicker";
import useCurrencyFormatter from "../../hooks/useCurrencyFormatter";
import { groupByKelompok, laciAllowed, pruneToppings, sofaTotalSeats } from "../../utils/customOrder";
import { useTranslation } from "../../translation";

const KATEGORI = [
  { name: "Sofa", icon: "sofa" },
  { name: "Dipan", icon: "bed-double" },
  { name: "Springbed", icon: "layers" },
  { name: "Kasur", icon: "bed" },
  { name: "Tambahan", icon: "package-plus" },
];
const MODEL_SEARCH_MIN = 8;

// Formulir spesifikasi: kategori, model, bahan/warna, konfigurasi. `form` murni state input; harga dari server.
const SpecForm = ({ catalog, form, setForm, onKategori, setsError, loading, catalogError, onRetry }) => {
  const { __ } = useTranslation();
  const money = useCurrencyFormatter();
  const [modelQuery, setModelQuery] = useState("");
  const set = (patch) => setForm((f) => ({ ...f, ...patch }));
  const model = catalog?.models?.find((m) => m.item_code === form.model);
  const catalogReady = catalog?.kategori === form.kategori && !catalog.models;
  const pickKategori = (k) => {
    setModelQuery("");
    onKategori(k);
  };

  // Tambahan tetap memakai bahan/warna yang sama bila model baru menyediakannya (harga per bahan langsung terlihat).
  const pickModel = (m) => {
    const keep = form.kategori === "Tambahan" && m.bahan_tersedia.includes(form.bahan);
    set({ model: m.item_code, bahan: keep ? form.bahan : "", warna: keep ? form.warna : "", kolam: false, tunggal: 0, toppings: {} });
  };

  // Ganti bahan: buang tambahan yang tak tersedia, dan laci bila kulit ini tak mendukungnya.
  const pickBahan = (patch) => {
    if (patch.bahan === form.bahan) return set(patch);
    set({
      ...patch,
      toppings: pruneToppings(form.toppings, catalog, patch.bahan),
      ...(laciAllowed(catalog, patch.bahan) ? {} : { laci: 0 }),
    });
  };

  const needle = modelQuery.trim().toLowerCase();
  const models = (catalog?.models ?? []).filter((m) => !needle || m.item_name.toLowerCase().includes(needle));
  const chip = (m) => (
    <button key={m.item_code} type="button" className="co-chip" aria-pressed={m.item_code === form.model} onClick={() => pickModel(m)}>
      {m.item_name}
      {form.kategori === "Tambahan" && m.harga_per_bahan?.[form.bahan] != null && (
        <span className="co-chip-hint">{money(m.harga_per_bahan[form.bahan])}</span>
      )}
    </button>
  );

  const allowTunggal = model?.dudukan_tunggal !== false;
  const laciOk = laciAllowed(catalog, form.bahan);
  const laciNames = (catalog?.laci_kulit_bahan ?? [])
    .map((code) => catalog.bahan.find((b) => b.item_code === code)?.item_name ?? code)
    .join(", ");

  return (
    <div className="co-card">
      <div>
        <div className="co-label">{__("Category")}</div>
        <div className="co-chips" role="group" aria-label={__("Category")}>
          {KATEGORI.map((k) => (
            <button key={k.name} type="button" className="co-chip co-chip-kategori" aria-pressed={k.name === form.kategori} onClick={() => pickKategori(k.name)}>
              <Icon name={k.icon} />
              {k.name}
            </button>
          ))}
        </div>
      </div>

      {!catalog && !catalogError && loading && (
        <div className="co-skeleton" role="status" aria-label={__("Loading...")}>
          <span /><span /><span />
        </div>
      )}
      <ErrorAlert message={catalogError}>
        <button type="button" className="pos-btn pos-btn-secondary co-retry" onClick={onRetry}>{__("Retry")}</button>
      </ErrorAlert>

      {catalog?.kategori === "Springbed" && form.kategori === "Springbed" && <SpringbedForm catalog={catalog} form={form} set={set} />}
      {catalog?.kategori === "Kasur" && form.kategori === "Kasur" && <KasurForm catalog={catalog} form={form} set={set} />}
      {catalogReady && (form.kategori === "Springbed" ? form.kain && form.lebar : form.item) && (
        <NumberField label={__("Quantity")} min={1} value={form.qty} onChange={(v) => set({ qty: v })} />
      )}

      {catalog?.models && (
        <>
          <div>
            <div className="co-label">{__("Model")}</div>
            {catalog.models.length > MODEL_SEARCH_MIN && (
              <TextField icon="search" value={modelQuery} onChange={setModelQuery} placeholder={__("Search model...")} aria-label={__("Search model...")} />
            )}
            {form.kategori === "Tambahan" ? (
              groupByKelompok(models, __("Other")).map(([kelompok, rows]) => (
                <div key={kelompok} className="co-topping-group" role="group" aria-label={kelompok}>
                  <div className="co-topping-title">{kelompok}</div>
                  <div className="co-chips">{rows.map(chip)}</div>
                </div>
              ))
            ) : (
              <div className="co-chips" role="group" aria-label={__("Model")}>{models.map(chip)}</div>
            )}
            {models.length === 0 && <div className="co-hint">{__("No model found")}</div>}
          </div>

          {model && (
            <BahanPicker
              bahan={catalog.bahan}
              tersedia={model.bahan_tersedia}
              value={form.bahan}
              warna={form.warna}
              onChange={pickBahan}
            />
          )}

          {model && form.bahan && model.jenis === "dudukan" && (
            <>
              <TextField
                label={__("Sets (seats per section, e.g. 221 211)")}
                value={form.sets}
                onChange={(v) => set({ sets: v })}
                inputMode="numeric"
                error={setsError}
              />
              {allowTunggal && <NumberField label={__("Single seats")} min={0} value={form.tunggal} onChange={(v) => set({ tunggal: v })} />}
              <div className="co-seats" aria-live="polite">
                <span>
                  {__("Total seats")}
                  <small>{allowTunggal ? __("Sets + single seats") : __("Sets")}</small>
                </span>
                <strong>{sofaTotalSeats(form.sets, form.tunggal, allowTunggal)}</strong>
              </div>
            </>
          )}

          {model && form.bahan && model.jenis === "dipan" && (
            <>
              <NumberField
                label={__("Width (cm)")}
                min={1}
                value={form.lebar}
                onChange={(v) => set({ lebar: v })}
                help={model.ukuran.length ? model.ukuran.join(" / ") : undefined}
              />
              <NumberField
                label={__("Drawers")}
                min={0}
                value={laciOk ? form.laci : 0}
                onChange={(v) => set({ laci: v })}
                disabled={!laciOk}
                help={laciOk ? undefined : laciNames ? __("Drawers on leather are only available for {names}.", { names: laciNames }) : __("Drawers are not available on leather.")}
              />
              {model.kolam && <CheckboxField label={__("Pool")} checked={form.kolam} onChange={(v) => set({ kolam: v })} />}
              <CheckboxField label={__("Disassembly and assembly")} checked={form.bongkar_pasang} onChange={(v) => set({ bongkar_pasang: v })} />
            </>
          )}

          {model && form.bahan && model.jenis !== "dudukan" && (
            <NumberField label={__("Quantity")} min={1} value={form.qty} onChange={(v) => set({ qty: v })} />
          )}

          {form.kategori === "Sofa" && model && form.bahan && catalog.tambahan_produk?.length > 0 && (
            <TambahanPicker items={catalog.tambahan_produk} bahan={form.bahan} toppings={form.toppings ?? {}} onChange={(toppings) => set({ toppings })} />
          )}
        </>
      )}
    </div>
  );
};

export default SpecForm;
