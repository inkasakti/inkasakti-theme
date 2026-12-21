// Frappe serves www/delivery.html through Jinja; the built index.html carries the {{csrf_token}} / {{boot}} placeholders.
import { copyFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

const from = new URL("../../inkasakti_theme/public/delivery/index.html", import.meta.url);
const to = new URL("../../inkasakti_theme/www/delivery.html", import.meta.url);
mkdirSync(new URL("./", to), { recursive: true });
copyFileSync(fileURLToPath(from), fileURLToPath(to));
console.log("copied index.html -> www/delivery.html");
