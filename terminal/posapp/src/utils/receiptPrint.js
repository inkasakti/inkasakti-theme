import { fastLogoLayout, imageToEscPos, textToEscPos } from "./escpos.js";

// Setelan printer disimpan per perangkat: tablet kasir dan HP admin bisa memakai printer berbeda.
const STORAGE_KEY = "ik-pos-printer";
const DEFAULT_PRINTER = { method: "dialog", paper: "80", autoPrint: false, textOnly: false, fastLogo: true };

export const getPrinter = () => {
	try {
		return { ...DEFAULT_PRINTER, ...JSON.parse(localStorage.getItem(STORAGE_KEY)) };
	} catch {
		return DEFAULT_PRINTER;
	}
};
export const savePrinter = (printer) => localStorage.setItem(STORAGE_KEY, JSON.stringify(printer));

// `dots`/`area`: lebar yang benar-benar dicetak kepala thermal 203 dpi.
const PAPERS = {
	80: { width: "80mm", font: "9pt", dots: 576, area: "72mm" },
	58: { width: "58mm", font: "7pt", dots: 384, area: "48mm" },
	a4: { width: "100%", font: "12pt", dots: 576, area: "72mm" },
};

const MM = 96 / 25.4;

// Elemen struk di luar layar, terpisah dari CSS aplikasi, untuk diukur lalu dijadikan gambar.
const withReceipt = async (html, width, font, run) => {
	const host = document.createElement("div");
	host.style.cssText = `position:fixed;left:-10000px;top:0;width:${width};--ik-lebar:${width};--ik-huruf:${font}`;
	const root = host.attachShadow({ mode: "open" });
	root.innerHTML = html;
	document.body.append(host);
	try {
		await Promise.all(
			[...root.querySelectorAll("img")].map(async (img) => {
				try {
					const blob = await (await fetch(img.src)).blob();
					if (!blob.type.startsWith("image/")) throw new Error("bukan gambar");
					img.src = await new Promise((resolve, reject) => {
						const reader = new FileReader();
						reader.onload = () => resolve(reader.result);
						reader.onerror = reject;
						reader.readAsDataURL(blob);
					});
					await img.decode();
				} catch {
					img.remove(); // struk tetap tercetak tanpa logo
				}
			}),
		);
		return await run(root, root.querySelector(".ik-struk"));
	} finally {
		host.remove();
	}
};

const renderCanvas = (html, { area, width, font }, dots, printable) =>
	withReceipt(html, printable ? area : width, font, async (root, receipt) => {
		if (printable) receipt.style.paddingInline = "0"; // tepi kosong sudah di luar area cetak
		const box = receipt.getBoundingClientRect();
		const scale = dots / box.width;
		const canvas = document.createElement("canvas");
		canvas.width = dots;
		canvas.height = Math.ceil(box.height * scale);
		const vars = `--ik-lebar:${box.width}px;--ik-huruf:${font}`;
		const body = [...root.children].map((node) => new XMLSerializer().serializeToString(node)).join("");
		const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${canvas.width}" height="${canvas.height}" viewBox="0 0 ${box.width} ${canvas.height / scale}"><foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml" style="${vars}">${body}</div></foreignObject></svg>`;
		const image = new Image();
		image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
		await image.decode();
		const context = canvas.getContext("2d");
		context.fillStyle = "#fff";
		context.fillRect(0, 0, canvas.width, canvas.height);
		context.drawImage(image, 0, 0);
		return canvas;
	});

export const receiptImageFile = async (html, name) => {
	const canvas = await renderCanvas(html, PAPERS[80], 1080, false);
	const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
	return new File([blob], `${name}.png`, { type: "image/png" });
};

// Dialog cetak browser/Android. Tinggi halaman = tinggi struk, supaya kertas rol tidak terbuang.
const printDialog = async (frame, html, paper) => {
	const { width, font } = PAPERS[paper];
	let page = "margin:12mm";
	if (paper !== "a4") {
		const height = await withReceipt(html, width, font, (root, receipt) => receipt.getBoundingClientRect().height);
		page = `size:${width} ${Math.ceil(height / MM) + 2}mm;margin:0`;
	}
	const doc = frame.contentDocument;
	const style = doc.getElementById("ik-cetak") ?? doc.head.appendChild(Object.assign(doc.createElement("style"), { id: "ik-cetak" }));
	style.textContent = `@page{${page}}@media print{:root{--ik-lebar:${width};--ik-huruf:${font}}}`;
	frame.contentWindow.focus();
	frame.contentWindow.print();
};

// Layanan BLE yang umum pada printer thermal; Chrome hanya membuka layanan yang disebut di sini.
const PRINTER_SERVICES = [
	"000018f0-0000-1000-8000-00805f9b34fb",
	"0000ff00-0000-1000-8000-00805f9b34fb",
	"0000ffe0-0000-1000-8000-00805f9b34fb",
	"0000fee7-0000-1000-8000-00805f9b34fb",
	"49535343-fe7d-4ae5-8fa9-9fafd205e455",
	"e7810a71-73ae-499d-8c15-faa9aef0c3f2",
];
// Web Bluetooth tidak mengekspos MTU. MTU ATT minimum 23 menyisakan 20 byte data.
const CHUNK = 20;
const UNACKNOWLEDGED_DELAY_MS = 10;

let device = null;
let output = null;

export const bluetoothSupported = () => Boolean(navigator.bluetooth);
export const bluetoothConnected = () => Boolean(device?.gatt.connected && output);

const openPrinter = async () => {
	const server = await device.gatt.connect();
	for (const service of await server.getPrimaryServices()) {
		const found = (await service.getCharacteristics()).find(
			({ properties }) => properties.writeWithoutResponse || properties.write,
		);
		if (found) return found;
	}
	device.gatt.disconnect();
	throw new Error("Perangkat ini tidak bisa dipakai mencetak. Pilih printer thermal yang mendukung Bluetooth LE.");
};

// Harus dipanggil dari ketukan: browser menampilkan daftar perangkat. Chrome meminta memilih lagi setelah POS dimuat ulang.
export const connectBluetooth = async ({ choose = false } = {}) => {
	if (!bluetoothSupported()) throw new Error("Browser ini tidak mendukung cetak Bluetooth. Pakai Chrome di Android.");
	if (choose || !device) {
		device = await navigator.bluetooth.requestDevice({ acceptAllDevices: true, optionalServices: PRINTER_SERVICES });
		output = null;
	}
	if (!bluetoothConnected()) output = await openPrinter();
	return device.name || "Printer Bluetooth";
};

export const writePrinterBytes = async (characteristic, bytes, { fast = false } = {}) => {
	// Mode cepat tetap mengirim potongan 20 byte agar paket tidak terpotong oleh MTU.
	const acknowledged = characteristic.properties.write
		&& (!fast || !characteristic.properties.writeWithoutResponse);
	for (let offset = 0; offset < bytes.length; offset += CHUNK) {
		const part = bytes.subarray(offset, offset + CHUNK);
		if (acknowledged) {
			await characteristic.writeValueWithResponse(part);
		} else {
			await characteristic.writeValueWithoutResponse(part);
			// Beri waktu untuk buffer printer saat perangkat tidak mengirim konfirmasi.
			await new Promise((resolve) => setTimeout(resolve, UNACKNOWLEDGED_DELAY_MS));
		}
	}
};

const printBluetooth = async (html, paper) => {
	await connectBluetooth();
	const canvas = await renderCanvas(html, PAPERS[paper], PAPERS[paper].dots, true);
	const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
	await writePrinterBytes(output, imageToEscPos(data, canvas.width, canvas.height));
};

const loadFastLogo = async (image, companyName) => {
	if (!image) return null;
	try {
		await image.decode();
		if (!image.naturalWidth || !image.naturalHeight) return null;
		const source = document.createElement("canvas");
		const sample = Math.min(1, 256 / Math.max(image.naturalWidth, image.naturalHeight));
		source.width = Math.max(1, Math.round(image.naturalWidth * sample));
		source.height = Math.max(1, Math.round(image.naturalHeight * sample));
		const sourceContext = source.getContext("2d");
		sourceContext.drawImage(image, 0, 0, source.width, source.height);
		const layout = fastLogoLayout(sourceContext.getImageData(0, 0, source.width, source.height), companyName);
		if (!layout) return null;
		const { left, top, sourceWidth, sourceHeight, width, height } = layout;
		const canvas = document.createElement("canvas");
		canvas.width = Math.ceil(width / 8) * 8;
		canvas.height = height;
		const context = canvas.getContext("2d");
		context.drawImage(source, left, top, sourceWidth, sourceHeight, Math.floor((canvas.width - width) / 2), 0, width, height);
		return context.getImageData(0, 0, canvas.width, canvas.height);
	} catch {
		return null;
	}
};

const printBluetoothText = async (frame, paper, fastLogo) => {
	const receipt = frame?.contentDocument?.querySelector(".ik-struk");
	if (!receipt?.innerText?.trim()) throw new Error("Isi struk belum tersedia. Tunggu pratinjau lalu cetak ulang.");
	await connectBluetooth();
	const divider = "-".repeat(paper === "58" ? 32 : 48);
	const sections = [...receipt.children]
		.map((block) => ({
			text: block.tagName === "HR" ? divider : block.innerText?.trim(),
			center: block.classList.contains("c"),
			bold: block.classList.contains("catatan-tebal"),
		}))
		.filter(({ text }) => text);
	const companyName = receipt.querySelector(".nama")?.textContent || "";
	const logo = fastLogo ? await loadFastLogo(receipt.querySelector("img"), companyName) : null;
	await writePrinterBytes(output, textToEscPos(sections, logo), { fast: true });
};

export const printReceipt = (frame, html) => {
	const { method, paper, textOnly, fastLogo } = getPrinter();
	if (method !== "bluetooth") return printDialog(frame, html, paper);
	return textOnly ? printBluetoothText(frame, paper, fastLogo) : printBluetooth(html, paper);
};
