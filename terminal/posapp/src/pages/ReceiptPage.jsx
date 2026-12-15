import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import Icon from "../components/common/Icon";
import { ErrorAlert } from "../components/common";
import ReceiptPaper from "../components/Receipt/ReceiptPaper";
import SettleModal from "../components/Receipt/SettleModal";
import { fetchReceipt, receiptPdfUrl } from "../api/Receipt";
import { bluetoothConnected, getPrinter, printReceipt, receiptImageFile } from "../utils/receiptPrint";
import { getServerMessage } from "../utils/serverError";
import useCurrencyFormatter from "../hooks/useCurrencyFormatter";
import useAuthStore from "../store/authStore";
import usePOSSessionStore from "../store/posSessionStore";

// Halaman STRUK: dibuka setelah pembayaran (state.autoPrint bila cetak otomatis menyala) atau dari daftar invoice.
const ReceiptPage = () => {
  const { name } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const frameRef = useRef(null);
  const money = useCurrencyFormatter();
  const [html, setHtml] = useState("");
  const [outstanding, setOutstanding] = useState(0);
  const [settling, setSettling] = useState(false);
  const [notice, setNotice] = useState("");
  const [printFeedback, setPrintFeedback] = useState("");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Halaman ini di luar AppLayout: bila dibuka langsung, shift dan format mata uang belum dimuat.
  const email = useAuthStore((s) => s.user?.email);
  useEffect(() => {
    const { hasOpeningEntry, checkOpeningEntry } = usePOSSessionStore.getState();
    if (!hasOpeningEntry) checkOpeningEntry(email);
  }, [email]);

  useEffect(() => {
    let cancelled = false;
    fetchReceipt(name)
      .then((data) => {
        if (cancelled) return;
        setHtml(data.html);
        setOutstanding(data.outstanding);
      })
      .catch((err) => !cancelled && setError(getServerMessage(err) || "Struk tidak bisa dimuat. Periksa koneksi lalu coba lagi."));
    return () => {
      cancelled = true;
    };
  }, [name, version]);

  const run = async (action) => {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      // Pengguna menutup lembar bagikan atau daftar perangkat Bluetooth: bukan kesalahan.
      if (err?.name !== "AbortError" && err?.name !== "NotFoundError") setError(err?.message || "Gagal memproses struk.");
    } finally {
      setBusy(false);
    }
  };

  const print = () => run(async () => {
    setPrintFeedback("");
    const { method, textOnly } = getPrinter();
    const started = performance.now();
    await printReceipt(frameRef.current, html);
    if (method === "bluetooth") {
      const seconds = ((performance.now() - started) / 1000).toLocaleString("id-ID", { maximumFractionDigits: 1 });
      setPrintFeedback(`Data dikirim dalam ${seconds} detik (${textOnly ? "mode cepat" : "mode gambar"}).`);
    }
  });

  const share = () =>
    run(async () => {
      const files = [await receiptImageFile(html, name)];
      if (!navigator.canShare?.({ files })) throw new Error("Browser ini tidak bisa membagikan gambar. Pakai Unduh PDF.");
      await navigator.share({ files, title: `Struk ${name}` });
    });

  const handleReady = () => {
    if (!location.state?.autoPrint) return;
    navigate(location.pathname, { replace: true, state: null }); // muat ulang halaman tidak mencetak lagi
    if (getPrinter().method === "bluetooth" && !bluetoothConnected()) {
      setError("Printer Bluetooth belum tersambung. Ketuk tombol cetak untuk memilih printer.");
      return;
    }
    print();
  };

  const settled = ({ change }) => {
    setSettling(false);
    setNotice(change > 0 ? `Pelunasan tersimpan. Kembalian ${money(change)}.` : "Pelunasan tersimpan.");
    if (getPrinter().autoPrint) navigate(location.pathname, { replace: true, state: { autoPrint: true } });
    setVersion((value) => value + 1);
  };

  const back = () => (location.key === "default" ? navigate("/posapp/invoices") : navigate(-1));

  return (
    <div className="ik-receipt-page">
      <header className="ik-receipt-bar">
        <button type="button" aria-label="Kembali" onClick={back}>
          <Icon name="arrow-left" />
        </button>
        <h1>STRUK</h1>
        <button type="button" aria-label="Unduh PDF" title="Unduh PDF" disabled={!html} onClick={() => window.open(receiptPdfUrl(name), "_blank")}>
          <Icon name="download" />
        </button>
        {navigator.share && (
          <button type="button" aria-label="Bagikan" title="Bagikan" disabled={!html || busy} onClick={share}>
            <Icon name="share-2" />
          </button>
        )}
        <button type="button" aria-label="Cetak" title="Cetak" disabled={!html || busy} onClick={print}>
          <Icon name="printer" />
        </button>
        <details className="ik-receipt-menu">
          <summary aria-label="Menu lain">
            <Icon name="ellipsis-vertical" />
          </summary>
          <div>
            <Link to={`/posapp/invoices/${encodeURIComponent(name)}`}>Detail invoice</Link>
            <Link to="/posapp/settings/receipt">Printer dan Struk</Link>
          </div>
        </details>
      </header>

      <main className="ik-receipt-scroll">
        <ErrorAlert message={error} />
        {notice && <div className="ik-receipt-notice" role="status">{notice}</div>}
        {printFeedback && <div className="ik-receipt-notice" role="status">{printFeedback}</div>}
        {html ? (
          <ReceiptPaper html={html} frameRef={frameRef} onReady={handleReady} />
        ) : (
          !error && (
            <div className="text-center py-5">
              <span className="spinner-border" role="status" aria-label="Memuat struk" />
            </div>
          )
        )}
      </main>

      <footer className="ik-receipt-foot">
        <button
          type="button"
          className={`pos-btn ${outstanding > 0 ? "pos-btn-secondary" : "pos-btn-primary"}`}
          onClick={() => navigate("/posapp/terminal")}
        >
          TRANSAKSI BARU
        </button>
        {outstanding > 0 && (
          <button type="button" className="pos-btn pos-btn-primary" onClick={() => setSettling(true)}>
            LUNASI PIUTANG
          </button>
        )}
      </footer>
      {settling && <SettleModal name={name} onClose={() => setSettling(false)} onDone={settled} />}
    </div>
  );
};

export default ReceiptPage;
