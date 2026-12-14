import { useEffect, useRef, useState } from "react";
import { Modal } from "../common";

// Foto bukti transfer langsung dari kamera belakang. Sengaja tanpa pilihan galeri/file,
// supaya bukti tidak bisa diambil dari foto lama (sama seperti absen swafoto).
const MAX_SIDE = 1600;
const QUALITY = 0.8;

const shrinkToJpeg = (video) => {
  const scale = Math.min(1, MAX_SIDE / Math.max(video.videoWidth, video.videoHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", QUALITY);
};

const ProofCamera = ({ modeOfPayment, onUse, onClose }) => {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [photo, setPhoto] = useState("");
  const [error, setError] = useState("");

  const stop = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  };

  // Kamera dinyalakan ulang setiap `session` berubah (awal buka dan tombol Ulangi).
  const [session, setSession] = useState(0);

  useEffect(() => {
    let cancelled = false;
    navigator.mediaDevices
      .getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
      })
      .catch(() => {
        if (!cancelled) setError("Kamera tidak tersedia. Izinkan kamera atau pilih metode bayar lain.");
      });
    return () => {
      cancelled = true;
      stop();
    };
  }, [session]);

  const take = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    setPhoto(shrinkToJpeg(video));
    stop();
  };

  const retake = () => {
    setPhoto("");
    setError("");
    setSession((n) => n + 1);
  };

  const close = () => {
    stop();
    onClose();
  };

  return (
    <Modal
      title="Foto Bukti Transfer"
      subtitle={`${modeOfPayment} — foto layar/struk bukti transfer pelanggan`}
      onClose={close}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" onClick={close}>Batal</button>
          {photo ? (
            <>
              <button type="button" className="pos-btn pos-btn-secondary" onClick={retake}>Ulangi</button>
              <button type="button" className="pos-btn pos-btn-primary" onClick={() => { onUse(photo); onClose(); }}>Pakai Foto</button>
            </>
          ) : (
            <button type="button" className="pos-btn pos-btn-primary" onClick={take} disabled={!!error}>📷 Ambil</button>
          )}
        </>
      }
    >
      {error ? (
        <div className="alert alert-warning mb-0">{error}</div>
      ) : photo ? (
        <img className="ik-proof-preview" src={photo} alt={`Bukti ${modeOfPayment}`} />
      ) : (
        <video ref={videoRef} className="ik-proof-video" playsInline muted autoPlay />
      )}
    </Modal>
  );
};

export default ProofCamera;
