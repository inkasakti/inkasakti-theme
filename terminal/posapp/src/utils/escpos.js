// Gambar struk -> perintah ESC/POS (GS v 0) untuk printer thermal.
const FEED_AND_CUT = [0x1b, 0x64, 4, 0x1d, 0x56, 66, 0];
const BAND_ROWS = 200; // printer murah menolak gambar yang terlalu tinggi sekaligus

// `rgba`: data ImageData; piksel gelap dicetak hitam. `width` kelipatan 8.
export const imageToEscPos = (rgba, width, height) => {
	const rowBytes = width / 8;
	const out = [0x1b, 0x40];
	for (let top = 0; top < height; top += BAND_ROWS) {
		const rows = Math.min(BAND_ROWS, height - top);
		out.push(0x1d, 0x76, 0x30, 0, rowBytes & 255, rowBytes >> 8, rows & 255, rows >> 8);
		for (let y = top; y < top + rows; y += 1) {
			for (let x = 0; x < width; x += 8) {
				let byte = 0;
				for (let bit = 0; bit < 8; bit += 1) {
					const i = (y * width + x + bit) * 4;
					const light = rgba[i] * 0.299 + rgba[i + 1] * 0.587 + rgba[i + 2] * 0.114;
					if (rgba[i + 3] > 127 && light < 160) byte |= 0x80 >> bit;
				}
				out.push(byte);
			}
		}
	}
	out.push(...FEED_AND_CUT); // maju 4 baris, potong (diabaikan printer tanpa pemotong)
	return Uint8Array.from(out);
};

export const textToEscPos = (text) => {
	// ASCII menghindari perbedaan code page dan karakter perintah dari isi transaksi.
	const printable = text.normalize("NFKD")
		.replace(/\p{M}/gu, "")
		.replace(/\r\n?/g, "\n")
		.replace(/\t/g, "  ")
		.replace(/[\x00-\x09\x0B-\x1F\x7F]/g, "")
		.replace(/[^\x20-\x7E\n]/gu, "?")
		.trimEnd();
	const body = new TextEncoder().encode(printable + "\n");
	const bytes = new Uint8Array(2 + body.length + FEED_AND_CUT.length);
	bytes.set([0x1b, 0x40]);
	bytes.set(body, 2);
	bytes.set(FEED_AND_CUT, 2 + body.length);
	return bytes;
};
