import { TextField, NumberField, CheckboxField } from "../common";
import BahanPicker from "./BahanPicker";
import SpringbedForm from "./SpringbedForm";
import KasurForm from "./KasurForm";
import { useTranslation } from "../../translation";

const KATEGORI = ["Sofa", "Dipan", "Springbed", "Kasur"];

// Formulir spesifikasi: kategori, model, bahan/warna, konfigurasi. `form` murni state input; harga dari server.
const SpecForm = ({ catalog, form, setForm, onKategori, setsError }) => {
  const { __ } = useTranslation();
  const set = (patch) => setForm((f) => ({ ...f, ...patch }));
  const model = catalog?.models?.find((m) => m.item_code === form.model);
  const catalogReady = catalog?.kategori === form.kategori && !catalog.models;

  return (
    <div className="co-card">
      <div>
        <div className="co-label">{__("Category")}</div>
        <div className="co-chips" role="group" aria-label={__("Category")}>
          {KATEGORI.map((k) => (
            <button
              key={k}
              type="button"
              className="co-chip"
              aria-pressed={k === form.kategori}
              onClick={() => onKategori(k)}
            >
              {k}
            </button>
          ))}
        </div>
      </div>

      {catalog?.kategori === "Springbed" && form.kategori === "Springbed" && <SpringbedForm catalog={catalog} form={form} set={set} />}
      {catalog?.kategori === "Kasur" && form.kategori === "Kasur" && <KasurForm catalog={catalog} form={form} set={set} />}
      {catalogReady && (form.kategori === "Springbed" ? form.kain && form.lebar : form.item) && (
        <NumberField label={__("Quantity")} min={1} value={form.qty} onChange={(v) => set({ qty: v })} />
      )}

      {catalog?.models && (
        <>
          <div>
            <div className="co-label">{__("Model")}</div>
            <div className="co-chips" role="group" aria-label={__("Model")}>
              {catalog.models.map((m) => (
                <button
                  key={m.item_code}
                  type="button"
                  className="co-chip"
                  aria-pressed={m.item_code === form.model}
                  onClick={() => set({ model: m.item_code, bahan: "", warna: "", kolam: false })}
                >
                  {m.item_name}
                </button>
              ))}
            </div>
          </div>

          {model && (
            <BahanPicker
              bahan={catalog.bahan}
              tersedia={model.bahan_tersedia}
              value={form.bahan}
              warna={form.warna}
              onChange={set}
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
              <NumberField label={__("Single seats")} min={0} value={form.tunggal} onChange={(v) => set({ tunggal: v })} />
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
              <NumberField label={__("Drawers")} min={0} value={form.laci} onChange={(v) => set({ laci: v })} />
              {model.kolam && <CheckboxField label={__("Pool")} checked={form.kolam} onChange={(v) => set({ kolam: v })} />}
              <CheckboxField label={__("Disassembly and assembly")} checked={form.bongkar_pasang} onChange={(v) => set({ bongkar_pasang: v })} />
            </>
          )}

          {model && form.bahan && (
            <NumberField label={__("Quantity")} min={1} value={form.qty} onChange={(v) => set({ qty: v })} />
          )}
        </>
      )}
    </div>
  );
};

export default SpecForm;
