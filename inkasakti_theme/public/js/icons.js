// Line icons, 24px grid, drawn with currentColor. ik_icons.svg(name) returns an inline <svg>.
(function () {
	const ICONS = {
		"home": "<path d=\"M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1Z\"/>",
		"grid": "<path d=\"M4 4h6v6H4ZM14 4h6v6h-6ZM4 14h6v6H4ZM14 14h6v6h-6Z\"/>",
		"users": "<path d=\"M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14a6 6 0 0 1 3.5 6\"/>",
		"userplus": "<path d=\"M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM2.5 20a6.5 6.5 0 0 1 13 0M19 8v6M16 11h6\"/>",
		"file": "<path d=\"M6 3h8l5 5v13H6ZM14 3v5h5M9 13h7M9 17h5\"/>",
		"cart": "<path d=\"M3 4h2l2.5 11h10L20 7H6.5M9 20h.01M17 20h.01\"/>",
		"box": "<path d=\"M12 3 4 7v10l8 4 8-4V7ZM4 7l8 4 8-4M12 11v10\"/>",
		"layers": "<path d=\"M12 3 3 8l9 5 9-5ZM3 13l9 5 9-5\"/>",
		"database": "<path d=\"M12 8c4.4 0 8-1.1 8-2.5S16.4 3 12 3 4 4.1 4 5.5 7.6 8 12 8ZM4 5.5v13C4 19.9 7.6 21 12 21s8-1.1 8-2.5v-13M4 12c0 1.4 3.6 2.5 8 2.5s8-1.1 8-2.5\"/>",
		"chart": "<path d=\"M5 20v-6M12 20V4M19 20v-10\"/>",
		"gear": "<path d=\"M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM12 2v3M12 19v3M4.9 4.9 7 7M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1\"/>",
		"help": "<path d=\"M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01\"/>",
		"logout": "<path d=\"M10 4H5v16h5M15 8l4 4-4 4M19 12H9\"/>",
		"chevron": "<path d=\"m9 6 6 6-6 6\"/>",
		"shop": "<path d=\"M4 17a8 8 0 0 1 16 0M3 20h18M12 9V6M10 6h4\"/>",
		"calendar": "<path d=\"M4 6h16v15H4ZM4 10h16M8 3v5M16 3v5\"/>",
		"invoice": "<path d=\"M6 3h12v18l-3-2-3 2-3-2-3 2ZM9 8h6M9 12h6\"/>",
		"wallet": "<path d=\"M3 7a2 2 0 0 1 2-2h13v4\"/><rect x=\"3\" y=\"7\" width=\"18\" height=\"13\" rx=\"2\"/><path d=\"M16 13.5h2\"/>",
		"clock": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><path d=\"M12 7v5l3.500 2\"/>",
		"receipt": "<path d=\"M6 3h12v18l-3-2-3 2-3-2-3 2z\"/><path d=\"M9 8h6M9 12h6\"/>",
		"target": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><circle cx=\"12\" cy=\"12\" r=\"5\"/><circle cx=\"12\" cy=\"12\" r=\"1\"/>",
		"refresh": "<path d=\"M20 11a8 8 0 0 0-14-4L4 9M4 4v5h5M4 13a8 8 0 0 0 14 4l2-2M20 20v-5h-5\"/>",
		"bag": "<path d=\"M6 8h12l1 13H5z\"/><path d=\"M9 8V6a3 3 0 0 1 6 0v2\"/>",
		"life": "<circle cx=\"12\" cy=\"12\" r=\"9\"/><circle cx=\"12\" cy=\"12\" r=\"4\"/><path d=\"M5.600 5.600l3.600 3.600M18.400 5.600l-3.600 3.600M5.600 18.400l3.600-3.600M18.400 18.400l-3.600-3.600\"/>"
	};
	const svg = (name) =>
		`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.file}</svg>`;
	window.ik_icons = { svg, names: Object.keys(ICONS) };
})();
