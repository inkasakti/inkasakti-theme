// Single source of truth for layout breakpoints. CSS media queries can't read
// custom properties, so the same numbers are repeated (as comments) in
// theme/tokens.css, theme/components.css and components/Cart/style.css — keep
// them in sync.
export const BREAKPOINT_TABLET = 640;
export const BREAKPOINT_DESKTOP = 1024;

// A phone held sideways is wider than the tablet breakpoint but only ~350-430px
// tall: the two-pane tablet layout leaves the cart a sliver there, so short
// landscape viewports get the phone layout too (a sheet cart, bottom nav).
export const MAX_PHONE_LANDSCAPE_HEIGHT = 500;
// A landscape tablet is just as short while its on-screen keyboard is open (the
// page resizes with it, see index.html). Switching to the phone layout then hid the
// cart with the payment dialog inside it, the field lost focus and the keyboard closed
// again. Phones stay under this width, tablets are wider.
export const MAX_PHONE_LANDSCAPE_WIDTH = 960;

export const MOBILE_QUERY = `(max-width: ${
	BREAKPOINT_TABLET - 0.02
}px), (max-width: ${MAX_PHONE_LANDSCAPE_WIDTH - 0.02}px) and (max-height: ${MAX_PHONE_LANDSCAPE_HEIGHT}px) and (orientation: landscape)`;
