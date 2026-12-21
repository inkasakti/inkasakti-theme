import { NavLink } from "react-router-dom";
import { Icon } from "./ui";

// The active tab carries the "pilar": thin yellow bar with a round head (see .tab-active in app.css).
export default function BottomNav({ isKepala }) {
	const tabs = [
		{ to: "/", label: "Trip", icon: "truck", end: true },
		...(isKepala ? [{ to: "/antrean", label: "Antrean", icon: "list" }] : []),
		{ to: "/armada", label: "Armada/BBM", icon: "fuel" },
		{ to: "/akun", label: "Akun", icon: "user" },
	];
	return (
		<nav className="bottom-nav no-print" aria-label="Menu utama">
			{tabs.map((t) => (
				<NavLink key={t.to} to={t.to} end={t.end} className={({ isActive }) => `tab ${isActive ? "tab-active" : ""}`}>
					<span className="pilar" aria-hidden="true" />
					<Icon name={t.icon} />
					<span>{t.label}</span>
				</NavLink>
			))}
		</nav>
	);
}
