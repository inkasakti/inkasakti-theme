// Loads the theme's browser scripts into a sandbox with a fake window, no Frappe.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
export const PUBLIC = path.join(ROOT, "inkasakti_theme/public");

export function load(...files) {
	const window = {};
	const sandbox = { window, console, __: (s, args) => (args ? s.replace(/\{(\d+)\}/g, (_, i) => args[i]) : s) };
	vm.createContext(sandbox);
	for (const f of files) vm.runInContext(fs.readFileSync(path.join(PUBLIC, "js", f), "utf8"), sandbox, { filename: f });
	return window;
}

export const allow = (overrides = {}) => ({
	can_read: () => true,
	can_create: () => true,
	has_app: () => true,
	...overrides,
});
export const plain = (x) => JSON.parse(JSON.stringify(x));
