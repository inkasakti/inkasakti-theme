import { NumberField, CheckboxField } from "../common";
import { kainAvailable, dipanAvailable } from "../../utils/customOrder";
import { useTranslation } from "../../translation";

// Springbed: lebar/twin, kain, dipan opsional + tambahannya. Yang tak berharga untuk lebar ini nonaktif (aria-disabled).
const SpringbedForm = ({ catalog, form, set }) => {
  const { __ } = useTranslation();
  const dipan = catalog.dipan.find((d) => d.item_code === form.dipan);
  // Dipan terpilih yang tak berharga untuk lebar ini tidak dikirim (pilihan dinonaktifkan di bawah).
  const dipanOk = dipan && dipanAvailable(dipan, catalog, form.lebar);
  const extra = catalog.tambahan;
  const sizes = form.twin ? catalog.ukuran_twin : catalog.ukuran;
  // Kain terpilih yang tak berharga untuk lebar baru dikosongkan agar tidak mengirim permintaan harga yang tak valid.
  const onLebar = (lebar) => {
    const kain = catalog.kain.find((k) => k.nama === form.kain);
    set({ lebar, ...(kain && !kainAvailable(kain, catalog, lebar, form.twin) ? { kain: "" } : {}) });
  };

  return (
    <>
      <NumberField
        label={__("Width (cm)")}
        min={1}
        value={form.lebar}
        onChange={onLebar}
        help={sizes.length ? sizes.join(" / ") : undefined}
      />
      <CheckboxField label={__("Twin")} checked={form.twin} onChange={(v) => set({ twin: v, dipan: "", kain: "" })} />

      <div>
        <div className="co-label">{__("Fabric")}</div>
        <div className="co-chips" role="group" aria-label={__("Fabric")}>
          {catalog.kain.map((k) => {
            const disabled = !kainAvailable(k, catalog, form.lebar, form.twin);
            return (
              <button
                key={k.nama}
                type="button"
                className="co-chip"
                aria-pressed={k.nama === form.kain}
                aria-disabled={disabled || undefined}
                tabIndex={disabled ? -1 : 0}
                onClick={() => !disabled && set({ kain: k.nama })}
              >
                {k.nama}
              </button>
            );
          })}
        </div>
      </div>

      {!form.twin && catalog.dipan.length > 0 && (
        <div>
          <div className="co-label">{__("Bed frame")}</div>
          <div className="co-chips" role="radiogroup" aria-label={__("Bed frame")}>
            {[{ item_code: "", item_name: __("No bed frame") }, ...catalog.dipan].map((d) => {
              const disabled = !!d.item_code && !dipanAvailable(d, catalog, form.lebar);
              return (
                <label key={d.item_code} className="co-chip d-inline-flex align-items-center gap-2" aria-disabled={disabled || undefined}>
                  <input
                    type="radio"
                    name="co-dipan"
                    checked={d.item_code === (dipanOk ? form.dipan : "")}
                    disabled={disabled}
                    onChange={() => set({ dipan: d.item_code, single_bed_knitting: false })}
                  />
                  {d.item_name}
                </label>
              );
            })}
          </div>
        </div>
      )}

      {dipanOk && (
        <>
          {extra.laci && <NumberField label={__("Drawers")} min={0} value={form.laci} onChange={(v) => set({ laci: v })} />}
          {extra.kolam && <CheckboxField label={__("Pool")} checked={form.kolam} onChange={(v) => set({ kolam: v })} />}
          {extra.sandaran_kayu && <CheckboxField label={__("Wooden backrest")} checked={form.sandaran_kayu} onChange={(v) => set({ sandaran_kayu: v })} />}
          {extra.kancing && <CheckboxField label={__("Buttons")} checked={form.kancing} onChange={(v) => set({ kancing: v })} />}
          {extra.single_bed_knitting && dipan.single_bed_knitting && (
            <CheckboxField label={__("Single bed knitting")} checked={form.single_bed_knitting} onChange={(v) => set({ single_bed_knitting: v })} />
          )}
        </>
      )}
    </>
  );
};

export default SpringbedForm;
