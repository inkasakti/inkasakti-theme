// Icons of the HR app: Frappe's own Lucide sprite (the same set as the desk and the POS), not drawn here.
// 24 x 24, 1.75 stroke, currentColor, so colour always comes from the tokens.
const SPRITE = "/assets/frappe/icons/lucide/icons.svg";

// app name -> Lucide name in the sprite
export const LUCIDE = {
	home: "house",
	chart: "chart-column",
	scan: "scan-face",
	activity: "list",
	user: "user",
	bell: "bell",
	leave: "calendar-x",
	receipt: "receipt",
	wallet: "wallet",
	payslip: "file-text",
	calendar: "calendar",
	fix: "clock-alert",
	swap: "arrow-left-right",
	more: "layout-grid",
	chevron: "chevron-right",
	back: "chevron-left",
	close: "x",
	lock: "lock",
	moon: "moon",
	logout: "log-out",
	check: "check",
	clock: "clock",
	id: "id-card",
};

const svg = (name) =>
	`<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><use href="${SPRITE}#icon-${name}"></use></svg>`;

export const ICONS = Object.fromEntries(Object.entries(LUCIDE).map(([key, name]) => [key, svg(name)]));
