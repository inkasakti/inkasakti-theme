import { useEffect, useRef } from "react";

const PATHS = {
	truck: "M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2 M15 18h-6 M14 9h4l4 4v4a1 1 0 0 1-1 1h-2 M7 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M17 21a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
	list: "M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01",
	user: "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
	fuel: "M3 22V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v17 M3 22h12 M15 10h2a2 2 0 0 1 2 2v3a2 2 0 0 0 4 0V8l-3-3 M6 8h6",
	qr: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h3v3h-3z M20 14v7h-3 M14 21h.01",
	camera: "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z M12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
	phone: "M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z",
	chat: "M21 11.5a8.4 8.4 0 0 1-9 8.4 8.5 8.5 0 0 1-3.8-.9L3 21l1.9-5.2A8.4 8.4 0 0 1 12 3a8.5 8.5 0 0 1 9 8.5z",
	print: "M6 9V2h12v7 M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2 M6 14h12v8H6z",
	check: "M20 6 9 17l-5-5",
	x: "M18 6 6 18 M6 6l12 12",
	wifiOff: "M2 2l20 20 M8.5 16.4a5 5 0 0 1 7 0 M2 8.8a15 15 0 0 1 4.2-2.6 M10.7 5.1A15 15 0 0 1 22 8.8 M5 12.9a10 10 0 0 1 5.2-2.7 M12 20h.01",
	plus: "M12 5v14 M5 12h14",
	moon: "M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z",
	map: "M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z M12 12a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
};

export const Icon = ({ name, size = 20 }) => (
	<svg className="ik-icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
		<path d={PATHS[name]} />
	</svg>
);

export const Modal = ({ title, onClose, children, footer, full = false, className = "" }) => {
	const ref = useRef(null);
	useEffect(() => {
		const prev = document.activeElement;
		ref.current?.focus();
		const onKey = (e) => e.key === "Escape" && onClose();
		window.addEventListener("keydown", onKey);
		return () => {
			window.removeEventListener("keydown", onKey);
			prev?.focus?.();
		};
	}, [onClose]);
	return (
		<div className="scrim no-print" onClick={(e) => e.target === e.currentTarget && onClose()}>
			<div className={`sheet ${full ? "sheet-full" : ""} ${className}`} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
				<div className="sheet-head">
					<h2>{title}</h2>
					<button type="button" className="btn btn-icon" onClick={onClose} aria-label="Tutup">
						<Icon name="x" />
					</button>
				</div>
				<div className="sheet-body">{children}</div>
				{footer && <div className="sheet-foot">{footer}</div>}
			</div>
		</div>
	);
};

export const Field = ({ label, children, hint }) => (
	<label className="field">
		<span className="field-label">{label}</span>
		{children}
		{hint && <span className="field-hint">{hint}</span>}
	</label>
);

export const Chip = ({ tone = "neutral", children }) => <span className={`chip chip-${tone}`}>{children}</span>;

export const Notice = ({ tone = "info", children }) => (
	<p className={`notice notice-${tone}`} role={tone === "danger" ? "alert" : "status"}>
		{children}
	</p>
);
