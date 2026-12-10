import { readFileSync, existsSync } from "node:fs";

const config = new URL("../../../sites/common_site_config.json", import.meta.url);
const webserver_port = existsSync(config) ? JSON.parse(readFileSync(config, "utf8")).webserver_port || 8000 : 8000;

export default {
	"^/(app|api|assets|files|private|login)": {
		target: `http://127.0.0.1:${webserver_port}`,
		ws: true,
		changeOrigin: true,
		secure: false,
		router: function (req) {
			const site_name = req.headers.host.split(":")[0];
			return `http://${site_name}:${webserver_port}`;
		},
	},
};
