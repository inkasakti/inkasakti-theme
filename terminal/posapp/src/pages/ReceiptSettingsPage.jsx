import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { CheckboxField, ErrorAlert, NumberField, PageHeader, PageLoader, SaveButton, SelectField, TextField } from "../components/common";
import ReceiptPaper from "../components/Receipt/ReceiptPaper";
import { fetchReceiptSettings, previewReceipt, saveReceiptSettings } from "../api/Receipt";
import { bluetoothSupported, connectBluetooth, getPrinter, savePrinter } from "../utils/receiptPrint";
import { getServerMessage } from "../utils/serverError";
import { toastSuccess } from "../store/toastStore";

const SWITCHES = [
  ["struk_logo", "Tampilkan logo"],
  ["struk_catatan_tebal", "Tebalkan catatan"],
  ["struk_no_struk", "Tampilkan No. struk"],
  ["struk_kasir", "Tampilkan kasir"],
  ["struk_alamat", "Tampilkan telepon dan alamat pelanggan"],
  ["struk_no_urut", "Tampilkan No. urut"],
  ["struk_satuan", "Tampilkan satuan di sebelah qty"],
  ["struk_total_qty", "Tampilkan total kuantitas"],
  ["struk_persen_pajak", "Tampilkan persentase pajak"],
  ["struk_tanda_tangan", "Tampilkan kolom tanda tangan piutang"],
];

const ReceiptSettingsPage = () => {
  const { setTopbar } = useOutletContext();
  const [printer, setPrinter] = useState(getPrinter);
  const [connection, setConnection] = useState("");
  const [printerError, setPrinterError] = useState("");
  const [form, setForm] = useState(null);
  const [canWrite, setCanWrite] = useState(false);
  const [sample, setSample] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setTopbar({ title: "Printer dan Struk" });
  }, [setTopbar]);

  useEffect(() => {
    fetchReceiptSettings()
      .then((data) => {
        setForm(data.settings);
        setCanWrite(data.can_write);
      })
      .catch((err) => setError(getServerMessage(err) || "Setelan struk tidak bisa dimuat."));
  }, []);

  useEffect(() => {
    if (!form) return undefined;
    let cancelled = false;
    const timer = setTimeout(() => {
      previewReceipt(form)
        .then((html) => !cancelled && setSample(html))
        .catch((err) => !cancelled && setError(getServerMessage(err) || "Contoh struk tidak bisa dimuat."));
    }, 400);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [form]);

  const updatePrinter = (key) => (value) => {
    const next = { ...printer, [key]: value };
    setPrinter(next);
    savePrinter(next);
  };

  const connect = async () => {
    setPrinterError("");
    try {
      setConnection(`Tersambung: ${await connectBluetooth({ choose: true })}`);
    } catch (err) {
      if (err?.name !== "NotFoundError") setPrinterError(err?.message || "Printer tidak bisa disambungkan.");
    }
  };

  const update = (key) => (value) => setForm((current) => ({ ...current, [key]: value }));

  const save = async () => {
    setError("");
    setSaving(true);
    try {
      setForm(await saveReceiptSettings(form));
      toastSuccess("Setelan struk disimpan");
    } catch (err) {
      setError(getServerMessage(err) || "Setelan struk gagal disimpan.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="px-3 px-md-4 py-3 py-md-4">
      <PageHeader
        title="Printer dan Struk"
        backTo="/posapp/settings"
        backLabel="Settings"
        actions={canWrite && <SaveButton saving={saving} onClick={save} />}
      />

      <div className="ik-receipt-settings">
        <div>
          <section className="pos-card mb-3 p-3 p-md-4">
            <h2 style={{ fontSize: 15, fontWeight: 600 }}>Pengaturan Printer</h2>
            <p className="text-muted" style={{ fontSize: 13 }}>Berlaku untuk perangkat ini saja dan langsung tersimpan.</p>
            <ErrorAlert message={printerError} />
            <SelectField
              label="Cara cetak"
              value={printer.method}
              onChange={updatePrinter("method")}
              options={[
                { value: "dialog", label: "Dialog cetak (printer WiFi, USB, PDF)" },
                { value: "bluetooth", label: "Printer thermal Bluetooth" },
              ]}
            />
            <SelectField
              label="Ukuran kertas"
              value={printer.paper}
              onChange={updatePrinter("paper")}
              options={[
                { value: "80", label: "Thermal 80 mm" },
                { value: "58", label: "Thermal 58 mm" },
                ...(printer.method === "dialog" || printer.paper === "a4" ? [{ value: "a4", label: "A4 / Letter" }] : []),
              ]}
            />
            <CheckboxField label="Cetak otomatis setelah pembayaran" checked={printer.autoPrint} onChange={updatePrinter("autoPrint")} />
            {printer.method === "bluetooth" && (
              <>
                <CheckboxField label="Mode cepat ODI" checked={Boolean(printer.textOnly)} onChange={updatePrinter("textOnly")} />
                {printer.textOnly && (
                  <CheckboxField label="Sertakan logo pada mode cepat" checked={Boolean(printer.fastLogo)} onChange={updatePrinter("fastLogo")} />
                )}
                <button type="button" className="pos-btn pos-btn-secondary" disabled={!bluetoothSupported()} onClick={connect}>
                  Sambungkan printer
                </button>
                <p className="text-muted mt-2 mb-0" style={{ fontSize: 13 }} role="status">
                  {!bluetoothSupported()
                    ? "Browser ini tidak mendukung cetak Bluetooth. Pakai Chrome di Android."
                    : connection || "Printer harus mendukung Bluetooth LE. Setelah POS dimuat ulang, printer dipilih lagi saat cetak pertama."}
                </p>
              </>
            )}
          </section>

          <section className="pos-card mb-3 p-3 p-md-4">
            <h2 style={{ fontSize: 15, fontWeight: 600 }}>Pengaturan Struk</h2>
            <p className="text-muted" style={{ fontSize: 13 }}>
              {form && !canWrite ? "Hanya admin yang bisa mengubah isi struk." : "Berlaku untuk semua perangkat setelah disimpan."}
            </p>
            <ErrorAlert message={error} />
            {!form ? (
              !error && <PageLoader />
            ) : (
              <>
                {SWITCHES.map(([key, label]) => (
                  <CheckboxField key={key} label={label} checked={Number(form[key])} disabled={!canWrite} onChange={(checked) => update(key)(checked ? 1 : 0)} />
                ))}
                <NumberField label="Lebar logo" suffix="mm" min={10} max={60} value={form.struk_lebar_logo} disabled={!canWrite} onChange={update("struk_lebar_logo")} />
                <TextField
                  label="Keterangan header"
                  help="Kosong = telepon dan NPWP dari data Company."
                  multiline
                  value={form.struk_header}
                  disabled={!canWrite}
                  onChange={update("struk_header")}
                />
                <TextField
                  label="Keterangan footer"
                  help="Baris kosong memberi jarak."
                  multiline
                  rows={7}
                  value={form.struk_footer}
                  disabled={!canWrite}
                  onChange={update("struk_footer")}
                />
              </>
            )}
          </section>
        </div>

        <section className="ik-receipt-sample" aria-label="Contoh struk">
          {sample && <ReceiptPaper html={sample} />}
        </section>
      </div>
    </div>
  );
};

export default ReceiptSettingsPage;
