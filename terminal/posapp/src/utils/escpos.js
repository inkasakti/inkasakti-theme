// Gambar struk -> perintah ESC/POS (GS v 0) untuk printer thermal.
const FEED_AND_CUT = [0x1b, 0x64, 4, 0x1d, 0x56, 66, 0];
const BAND_ROWS = 200; // printer murah menolak gambar yang terlalu tinggi sekaligus

// `rgba`: data ImageData; piksel gelap dicetak hitam. `width` kelipatan 8.
const raster = (rgba, width, height, threshold = 160) => {
	const rowBytes = width / 8;
	const out = [];
	for (let top = 0; top < height; top += BAND_ROWS) {
		const rows = Math.min(BAND_ROWS, height - top);
		out.push(0x1d, 0x76, 0x30, 0, rowBytes & 255, rowBytes >> 8, rows & 255, rows >> 8);
		for (let y = top; y < top + rows; y += 1) {
			for (let x = 0; x < width; x += 8) {
				let byte = 0;
				for (let bit = 0; bit < 8; bit += 1) {
					const i = (y * width + x + bit) * 4;
					const light = rgba[i] * 0.299 + rgba[i + 1] * 0.587 + rgba[i + 2] * 0.114;
					if (rgba[i + 3] > 127 && light < threshold) byte |= 0x80 >> bit;
				}
				out.push(byte);
			}
		}
	}
	return out;
};

export const imageToEscPos = (rgba, width, height) =>
	Uint8Array.from([0x1b, 0x40].concat(raster(rgba, width, height), FEED_AND_CUT));

const encodeText = (text) => {
	// ASCII menghindari perbedaan code page dan karakter perintah dari isi transaksi.
	const printable = text.normalize("NFKD")
		.replace(/\p{M}/gu, "")
		.replace(/\r\n?/g, "\n")
		.replace(/\t/g, "  ")
		.replace(/[\x00-\x09\x0B-\x1F\x7F]/g, "")
		.replace(/[^\x20-\x7E\n]/gu, "?")
		.trimEnd();
	return new TextEncoder().encode(printable + "\n");
};

export const textToEscPos = (receipt, logo) => {
	const sections = typeof receipt === "string" ? [{ text: receipt }] : receipt;
	const parts = [[0x1b, 0x40]];
	let centered = false;
	if (logo) {
		// Logo berwarna kuning tetap terlihat setelah dikonversi ke hitam-putih.
		parts.push([0x1b, 0x61, 1], raster(logo.data, logo.width, logo.height, 220), [0x0a]);
		centered = true;
	}
	for (const { text, center = false, bold = false } of sections) {
		if (center !== centered) {
			parts.push([0x1b, 0x61, Number(center)]);
			centered = center;
		}
		if (bold) parts.push([0x1b, 0x45, 1]);
		parts.push(encodeText(text));
		if (bold) parts.push([0x1b, 0x45, 0]);
	}
	parts.push(FEED_AND_CUT);
	const bytes = new Uint8Array(parts.reduce((size, part) => size + part.length, 0));
	let offset = 0;
	for (const part of parts) {
		bytes.set(part, offset);
		offset += part.length;
	}
	return bytes;
};
