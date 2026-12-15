import { useState } from "react";
import "./style.css";

/** Lembar struk dengan tepi bawah sobek. HTML dari server tampil di iframe tanpa skrip, terpisah dari CSS aplikasi. */
const ReceiptPaper = ({ html, frameRef, onReady }) => {
  const [height, setHeight] = useState(400);
  return (
    <div className="ik-paper">
      <iframe
        ref={frameRef}
        title="Struk"
        sandbox="allow-same-origin allow-modals"
        style={{ height }}
        srcDoc={`<!doctype html><html lang="id"><head><meta charset="utf-8"><style>:root{--ik-lebar:100%;--ik-huruf:14px}body{margin:0;background:#fff}</style></head><body>${html}</body></html>`}
        onLoad={(e) => {
          setHeight(e.currentTarget.contentDocument.body.scrollHeight);
          onReady?.();
        }}
      />
    </div>
  );
};

export default ReceiptPaper;
