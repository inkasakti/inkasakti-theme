// Pesanan Inkasakti SPA (Vue 3 ESM, zero build step).
// Uses var(--ik-*) tokens only (via app.css), Vue text interpolation only, and safeLocalUrl for links/images.
import { createApp, reactive, computed, ref, watch, nextTick, onMounted, onUnmounted } from "vue";
import * as C from "./core.js";
import * as api from "./api.js";

const IkIcon = {
	props: { name: { type: String, required: true } },
	template: `<svg class="ik-icon" aria-hidden="true"><use :href="'/assets/frappe/icons/lucide/icons.svg#icon-' + name"></use></svg>`,
};

const MODE_LABELS = {
	manajer: "Manajer",
	tukang: "Tukang",
	accounting: "Accounting",
};

function currentTheme() {
	return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
}

function setTheme(next) {
	document.documentElement.setAttribute("data-theme", next);
	try {
		localStorage.setItem("pesanan-theme", next);
	} catch {
		// Storage unavailable in private mode; DOM attribute still applies.
	}
}

function normalizeCustomLine(row) {
	const stockObj = row.fabric_stock && typeof row.fabric_stock === "object" ? row.fabric_stock : null;
	return {
		sales_order: row.sales_order || row.name || "",
		sales_order_item: row.sales_order_item || row.item_row || row.row_name || "",
		customer: row.customer_name || row.customer || "",
		category: row.category || row.kategori || "Sofa",
		item_code: row.item_code || "",
		model: row.model || row.item_name || row.item_code || "",
		fabric: row.fabric || row.kain || "",
		color: row.color || row.warna || "",
		specification: typeof row.specification === "string"
			? row.specification
			: (row.spesifikasi || (row.specification ? JSON.stringify(row.specification) : "")),
		due_date: row.due_date || row.delivery_date || row.tanggal_target || "",
		qty: Number(row.qty || 1),
		satuan: row.satuan || row.uom || "",
		has_card: Boolean(row.has_card),
		card_name: row.card_name || "",
		dp_entries: Array.isArray(row.dp_entries) ? row.dp_entries : [],
		dp_total: row.dp_paid ?? row.dp_total ?? row.total_dp ?? null,
		customer_balance: row.customer_balance ?? row.sisa_tagihan ?? null,
		status_bayar: row.status_bayar || "",
		fabric_stock: stockObj ? stockObj.actual_qty : (row.fabric_stock ?? row.stock_qty ?? row.actual_qty ?? null),
		fabric_uom: stockObj ? (stockObj.stock_uom || "") : (row.fabric_uom || row.stock_uom || ""),
		delivery_status: row.delivery_status || "",
		delivery_url: C.safeLocalUrl(row.delivery_url) || "/delivery",
	};
}

function normalizeReadyModel(row) {
	return {
		item_code: row.item_code || row.name || "",
		model: row.model || row.item_name || row.item_code || "",
		kategori: row.kategori || row.category || "Sofa",
		satuan: row.satuan || row.uom || "",
		kain: row.kain || row.fabric || "",
		warna: row.warna || row.color || "",
		actual_qty: row.actual_qty ?? null,
		stock_uom: row.stock_uom || "",
	};
}

function normalizeMaterial(row) {
	return {
		item_code: row.item_code || row.name || "",
		label: row.item_name || row.bahan_name || row.kain || row.fabric || row.item_code || "",
		kain: row.bahan_name || row.kain || row.fabric || row.item_name || "",
		warna: row.color || row.warna || "",
		stock_qty: row.actual_qty ?? row.stock_qty ?? null,
		uom: row.stock_uom || row.uom || "",
		warehouse: row.warehouse || "",
	};
}

const App = {
	components: { IkIcon },
	setup() {
		const initialUser = window.pesanan_boot?.user || "";
		const state = reactive({
			loading: true,
			authState: initialUser === "Guest" ? "guest" : "checking",
			authError: "",
			boot: null,
			mode: "",
			tab: "papan",
			theme: currentTheme(),
			toast: "",
			error: "",
			busy: false,

			// Login form
			loginUsr: "",
			loginPwd: "",

			// Manager data
			board: [],
			tukang: [],
			manajer: [],
			reports: [],
			reportStatusFilter: "Menunggu",
			pendingReportsCount: 0,
			recaps: [],
			recapDate: "",
			recapPreview: null,
			recapDetail: null,
			customLines: [],
			customLinesError: "",
			readyModels: [],
			materials: [],
			includeInactiveTukang: false,

			// Board filters
			boardSegment: "Semua",
			boardSearch: "",
			boardTukang: "",
			boardPic: "",

			// Tukang data
			myTasks: [],
			includeDoneTasks: false,
			myEarnings: null,

			// Active detail / modal sheet
			sheet: null, // null | order | create | material | assign | withdraw | rates | delegate | cancelOrder | accept | returnReport | cancelReceipt | recapDetail | cancelRecap | recordFunds | payTukang | reportIssue | resolveIssue | reportResult | editTukang
			sheetError: "",
			orderDetail: null,
			activeReport: null,
			activeAssignment: null,
			activeReceipt: null,
			activeSlip: null,

			// Form models
			createForm: {
				jenis: "Custom",
				sales_order: "",
				sales_order_item: "",
				sourceQty: null,
				kategori: "Sofa",
				item_code: "",
				model: "",
				kain: "",
				warna: "",
				spesifikasi: "",
				satuan: "Set",
				qty: 1,
				tanggal_target: "",
				pic: "",
				foto_data_url: "",
				customSearch: "",
			},
			materialForm: { bahan_status: "Siap", catatan: "" },
			assignForm: {
				tukang: "",
				qty: 1,
				tarif: 0,
				ekstra: [],
				overflowWarning: "",
			},
			withdrawForm: { alasan: "" },
			ratesForm: { rows: [] },
			delegateForm: { pic: "", alasan: "" },
			cancelOrderForm: { alasan: "" },
			acceptForm: { qtyMap: {}, catatan: "" },
			returnForm: { alasan: "" },
			cancelReceiptForm: { alasan: "" },
			cancelRecapForm: { alasan: "" },
			recordFundsForm: { jumlah: 0, penerima: "", metode: "", referensi: "", catatan: "" },
			payTukangForm: { jumlah: 0, metode: "", penerima: "", referensi: "", catatan: "" },
			issueForm: { kendala_jenis: "Bahan", kendala: "" },
			resolveForm: { catatan: "" },
			reportResultForm: { qtyMap: {}, catatan: "", foto_data_url: "" },
			tukangForm: {
				name: null,
				nama: "",
				user: "",
				aktif: true,
				bisa_sofa: true,
				bisa_dipan: false,
				catatan: "",
				kapasitas: { Set: "", Dudukan: "", Unit: "", Buah: "" },
			},
			settingsForm: {
				hari_pembayaran: "Sabtu",
				jam_tutup_rekap: "",
				perlakuan_laporan_terlambat: "Masuk Periode Berikutnya",
				satu_tukang_per_sofa: true,
				wajib_foto_referensi: false,
				wajib_foto_hasil: false,
				satuan_default_sofa_promo: "Set",
				satuan_default_sofa_custom: "Dudukan",
				satuan_default_dipan: "Unit",
				daftar_tahap_kerja: "",
				daftar_metode_bayar: "",
			},
			settingsNotice: "",
		});

		let toastTimer = null;
		function showToast(msg) {
			state.toast = msg;
			clearTimeout(toastTimer);
			toastTimer = setTimeout(() => {
				state.toast = "";
			}, 3600);
		}

		const cfg = computed(() => C.resolveSettings(state.boot || {}));
		const roles = computed(() => state.boot?.roles || {});
		const modes = computed(() => C.availableModes(roles.value));
		const tabs = computed(() => C.tabsForMode(state.mode, roles.value));
		const canAcc = computed(() => Boolean(roles.value.penerima_hasil || roles.value.istimewa));
		const canManage = computed(() => Boolean(roles.value.manajer || roles.value.istimewa));
		const canAccounting = computed(() => Boolean(roles.value.accounting || roles.value.istimewa));
		const isOrderPic = computed(() => {
			if (!state.orderDetail) return false;
			return Boolean(roles.value.istimewa || (roles.value.manajer && state.orderDetail.pic === state.boot?.user));
		});
		const requirePicSelect = computed(() => {
			if (!state.boot) return false;
			return !state.manajer.some((m) => m.user === state.boot.user);
		});

		const customLinesByKey = computed(() => {
			const map = new Map();
			for (const line of state.customLines) {
				if (line.sales_order_item) map.set(line.sales_order_item, line);
			}
			return map;
		});

		const filteredCustomLines = computed(() => {
			const unlinked = state.customLines.filter((l) => !l.has_card);
			const q = state.createForm.customSearch.trim().toLowerCase();
			if (!q) return unlinked;
			return unlinked.filter((l) =>
				[l.sales_order, l.customer, l.model, l.fabric, l.color].some((v) => String(v || "").toLowerCase().includes(q)),
			);
		});

		const filteredBoard = computed(() => {
			const q = state.boardSearch.trim().toLowerCase();
			return state.board.filter((card) => {
				if (state.boardSegment === "Custom" && card.jenis !== "Custom") return false;
				if (state.boardSegment === "Ready Stock" && card.jenis !== "Ready Stock") return false;
				if (state.boardSegment === "Kendala" && !card.ada_kendala) return false;
				if (state.boardPic && card.pic !== state.boardPic) return false;
				if (state.boardTukang && !(card.penugasan || []).some((p) => p.tukang === state.boardTukang && p.status !== "Ditarik")) {
					return false;
				}
				if (q) {
					const hay = [card.name, card.model, card.kain, card.warna, card.customer, card.sales_order, card.pic_nama]
						.map((v) => String(v || "").toLowerCase())
						.join(" ");
					if (!hay.includes(q)) return false;
				}
				return true;
			});
		});

		const boardColumns = computed(() =>
			C.KANBAN_COLUMNS.map((col) => ({
				status: col,
				cards: filteredBoard.value.filter((c) => c.status === col),
			})),
		);

		const kpi = computed(() => {
			const all = state.board;
			return {
				antrean: all.filter((c) => c.status === "Antrean").length,
				dikerjakan: all.filter((c) => c.status === "Ditugaskan" || c.status === "Dikerjakan").length,
				menungguAcc: state.pendingReportsCount,
				kendala: all.filter((c) => c.ada_kendala).length,
			};
		});

		const eligibleTukangForOrder = computed(() => {
			const cat = state.orderDetail?.kategori;
			return state.tukang.filter((t) => {
				if (!t.aktif) return false;
				if (cat === "Sofa") return Boolean(t.bisa_sofa);
				if (cat === "Dipan") return Boolean(t.bisa_dipan);
				return true;
			});
		});

		function syncSettingsForm() {
			const c = cfg.value;
			state.settingsForm.hari_pembayaran = c.hariPembayaran;
			state.settingsForm.jam_tutup_rekap = c.jamTutupRekap;
			state.settingsForm.perlakuan_laporan_terlambat = c.perlakuanTerlambat;
			state.settingsForm.satu_tukang_per_sofa = c.satuTukangPerSofa;
			state.settingsForm.wajib_foto_referensi = c.wajibFotoReferensi;
			state.settingsForm.wajib_foto_hasil = c.wajibFotoHasil;
			state.settingsForm.satuan_default_sofa_promo = c.satuanDefaultSofaPromo;
			state.settingsForm.satuan_default_sofa_custom = c.satuanDefaultSofaCustom;
			state.settingsForm.satuan_default_dipan = c.satuanDefaultDipan;
			state.settingsForm.daftar_tahap_kerja = c.tahapOpsi.join(", ");
			state.settingsForm.daftar_metode_bayar = c.metodeBayarOpsi.join(", ");
		}

		function defaultRecapDate(boot = state.boot) {
			if (!boot) return "";
			const resolved = C.resolveSettings(boot);
			return boot.tanggal_rekap_terakhir || C.latestPayoutDate(boot.hari_ini, resolved.hariPembayaran) || "";
		}

		function isUncertainError(err) {
			return Boolean(err && (err.network || !err.status || err.status >= 500 || err.status === 408));
		}

		function refreshOrderQuiet(name) {
			if (!name) return;
			api.getOrder(name).then((detail) => {
				if (state.orderDetail?.name === name) state.orderDetail = detail;
			}).catch(() => {});
		}

		function refreshRecapQuiet(name) {
			if (!name) return;
			api.getRecap(name).then((detail) => {
				if (state.recapDetail?.name === name) {
					state.recapDetail = detail;
					if (state.activeSlip) {
						const updated = (detail.slip || []).find((s) => s.name === state.activeSlip.name);
						if (updated) state.activeSlip = updated;
					}
				}
			}).catch(() => {});
		}

		const scrimRef = ref(null);
		let lastFocusedEl = null;

		watch(
			() => state.sheet,
			(next, prev) => {
				if (next && !prev) {
					lastFocusedEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
				}
				if (next) {
					nextTick(() => {
						const dialog = scrimRef.value?.querySelector(".sheet");
						if (dialog instanceof HTMLElement) dialog.focus();
					});
				} else if (prev) {
					const target = lastFocusedEl;
					lastFocusedEl = null;
					nextTick(() => {
						if (target && target.isConnected && typeof target.focus === "function") {
							target.focus();
						}
					});
				}
			},
		);

		function closeSheet() {
			state.sheet = null;
			state.sheetError = "";
			state.assignForm.overflowWarning = "";
		}

		function onKeydown(ev) {
			if (ev.key === "Escape" && state.sheet) {
				ev.preventDefault();
				closeSheet();
			}
		}

		function toggleTheme() {
			state.theme = state.theme === "dark" ? "light" : "dark";
			setTheme(state.theme);
		}

		function setHashTab(tab) {
			try {
				if (window.location.hash.slice(1) !== tab) {
					window.location.hash = tab;
				}
			} catch {
				// Ignore if history API restricted.
			}
		}

		function onHashChange() {
			if (!state.boot) return;
			const next = C.parseRoute(window.location.hash.slice(1), roles.value, state.mode);
			if (next !== state.tab) {
				state.tab = next;
				loadTab(next);
			}
		}

		function switchMode(nextMode) {
			if (!modes.value.includes(nextMode)) return;
			state.mode = nextMode;
			const nextTab = C.defaultTab(roles.value, nextMode);
			state.tab = nextTab;
			setHashTab(nextTab);
			loadTab(nextTab);
		}

		function selectTab(tab) {
			state.tab = tab;
			setHashTab(tab);
			loadTab(tab);
		}

		async function loadCustomLinesQuiet() {
			try {
				const rows = await api.sourceCustomLines({ include_linked: 1 });
				state.customLines = Array.isArray(rows) ? rows.map(normalizeCustomLine) : [];
				state.customLinesError = "";
			} catch (err) {
				state.customLinesError = err.message || "Sumber pesanan custom belum tersedia.";
			}
		}

		async function loadReadySourcesQuiet() {
			try {
				const [models, mats] = await Promise.all([
					api.sourceReadyStockModels().catch(() => []),
					api.sourceMaterials().catch(() => []),
				]);
				state.readyModels = Array.isArray(models) ? models.map(normalizeReadyModel) : [];
				state.materials = Array.isArray(mats) ? mats.map(normalizeMaterial) : [];
			} catch {
				// Manual input remains available.
			}
		}

		async function loadBoard() {
			const [board, tukang, manajer, pending] = await Promise.all([
				api.listBoard({}),
				api.listTukang(state.includeInactiveTukang ? 1 : 0),
				api.listManajer(),
				api.listReports("Menunggu").catch(() => []),
			]);
			state.board = Array.isArray(board) ? board : [];
			state.tukang = Array.isArray(tukang) ? tukang : [];
			state.manajer = Array.isArray(manajer) ? manajer : [];
			state.pendingReportsCount = Array.isArray(pending) ? pending.length : 0;
			loadCustomLinesQuiet();
		}

		async function loadAcc() {
			const rows = await api.listReports(state.reportStatusFilter);
			state.reports = Array.isArray(rows) ? rows : [];
			if (state.reportStatusFilter === "Menunggu") {
				state.pendingReportsCount = state.reports.length;
			} else {
				const pending = await api.listReports("Menunggu").catch(() => []);
				state.pendingReportsCount = Array.isArray(pending) ? pending.length : 0;
			}
		}

		async function loadRekap() {
			if (!state.recapDate && state.boot) {
				state.recapDate = defaultRecapDate(state.boot);
			}
			const [recapsRes, previewRes, manajerRes] = await Promise.allSettled([
				api.listRecaps(0, 30),
				canManage.value ? api.previewRecap(state.recapDate || "") : Promise.resolve(null),
				canManage.value && !state.manajer.length ? api.listManajer() : Promise.resolve(null),
			]);
			if (recapsRes.status === "fulfilled") {
				state.recaps = Array.isArray(recapsRes.value) ? recapsRes.value : [];
			} else {
				state.error = recapsRes.reason?.message || "Gagal memuat daftar rekap.";
			}
			if (canManage.value) {
				if (previewRes.status === "fulfilled") {
					state.recapPreview = previewRes.value || null;
					if (!state.recapDate && previewRes.value?.tanggal) state.recapDate = previewRes.value.tanggal;
				} else {
					state.recapPreview = null;
					if (!state.error) state.error = previewRes.reason?.message || "Gagal memuat pratinjau rekap.";
				}
				if (manajerRes.status === "fulfilled" && Array.isArray(manajerRes.value)) {
					state.manajer = manajerRes.value;
				}
			}
		}

		async function loadTugas() {
			const rows = await api.myTasks(state.includeDoneTasks ? 1 : 0);
			state.myTasks = Array.isArray(rows) ? rows : [];
		}

		async function loadUpah() {
			state.myEarnings = await api.myEarnings();
		}

		async function loadAkun() {
			syncSettingsForm();
			if (canManage.value) {
				const [tukang, manajer] = await Promise.all([
					api.listTukang(state.includeInactiveTukang ? 1 : 0),
					api.listManajer().catch(() => []),
				]);
				state.tukang = Array.isArray(tukang) ? tukang : [];
				state.manajer = Array.isArray(manajer) ? manajer : [];
			}
		}

		async function loadTab(tab = state.tab) {
			state.error = "";
			state.loading = true;
			try {
				if (tab === "papan") await loadBoard();
				else if (tab === "acc") await loadAcc();
				else if (tab === "rekap") await loadRekap();
				else if (tab === "tugas") await loadTugas();
				else if (tab === "upah") await loadUpah();
				else if (tab === "akun") await loadAkun();
			} catch (err) {
				state.error = err.message || "Gagal memuat data.";
			} finally {
				state.loading = false;
			}
		}

		async function bootstrap() {
			state.loading = true;
			state.authError = "";
			try {
				const boot = await api.getBoot();
				state.boot = boot;
				state.authState = "ready";
				state.recapDate = defaultRecapDate(boot);
				syncSettingsForm();
				const avail = C.availableModes(boot.roles);
				if (!avail.length) {
					state.authState = "denied";
					state.authError = "Akun ini belum memiliki akses Pesanan.";
					return;
				}
				if (!avail.includes(state.mode)) state.mode = avail[0];
				const startTab = C.parseRoute(window.location.hash.slice(1) || window.location.pathname, boot.roles, state.mode);
				state.tab = startTab;
				setHashTab(startTab);
				await loadTab(startTab);
			} catch (err) {
				const user = window.pesanan_boot?.user || "";
				if (user === "Guest" || err.status === 401) {
					state.authState = "guest";
				} else if (err.status === 403) {
					state.authState = "denied";
					state.authError = err.message || "Akun ini belum memiliki akses Pesanan.";
				} else {
					state.authState = "guest";
					state.authError = err.message || "Silakan masuk untuk melanjutkan.";
				}
			} finally {
				state.loading = false;
			}
		}

		async function submitLogin() {
			if (!state.loginUsr.trim() || !state.loginPwd) {
				state.authError = "Isi email/username dan kata sandi.";
				return;
			}
			state.busy = true;
			state.authError = "";
			try {
				await api.login(state.loginUsr.trim(), state.loginPwd);
				state.loginPwd = "";
				if (window.pesanan_boot) window.pesanan_boot.user = state.loginUsr.trim();
				await bootstrap();
			} catch (err) {
				state.authError = err.message || "Gagal masuk. Periksa akun dan kata sandi.";
			} finally {
				state.busy = false;
			}
		}

		async function doLogout() {
			state.busy = true;
			try {
				await api.logout();
			} catch {
				// Proceed to guest state even if session already expired.
			} finally {
				state.boot = null;
				state.authState = "guest";
				state.authError = "";
				state.busy = false;
				if (window.pesanan_boot) window.pesanan_boot.user = "Guest";
			}
		}

		// --- Order detail & manager sheets ---

		async function openOrder(pesananName) {
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.getOrder(pesananName);
				state.sheet = "order";
			} catch (err) {
				showToast(err.message);
			} finally {
				state.busy = false;
			}
		}

		function openCreateSheet() {
			state.sheetError = "";
			const defaultPic = state.manajer.some((m) => m.user === state.boot?.user) ? state.boot.user : (state.manajer[0]?.user || "");
			Object.assign(state.createForm, {
				jenis: "Custom",
				sales_order: "",
				sales_order_item: "",
				sourceQty: null,
				kategori: "Sofa",
				item_code: "",
				model: "",
				kain: "",
				warna: "",
				spesifikasi: "",
				satuan: C.defaultSatuanFor({ jenis: "Custom", kategori: "Sofa" }, cfg.value),
				qty: 1,
				tanggal_target: "",
				pic: defaultPic,
				foto_data_url: "",
				customSearch: "",
			});
			state.sheet = "create";
			loadCustomLinesQuiet();
			loadReadySourcesQuiet();
		}

		function onCreateJenisChange(nextJenis) {
			if (state.createForm.jenis === nextJenis) return;
			state.createForm.jenis = nextJenis;
			state.createForm.satuan = C.defaultSatuanFor(
				{ jenis: nextJenis, kategori: state.createForm.kategori },
				cfg.value,
			);
		}

		function pickCustomLine(line) {
			state.createForm.sales_order = line.sales_order;
			state.createForm.sales_order_item = line.sales_order_item;
			state.createForm.sourceQty = line.qty;
			state.createForm.kategori = line.category;
			state.createForm.model = line.model;
			state.createForm.kain = line.fabric;
			state.createForm.warna = line.color;
			state.createForm.spesifikasi = line.specification;
			state.createForm.satuan = C.SATUAN_ORDER.includes(line.satuan)
				? line.satuan
				: C.defaultSatuanFor({ jenis: "Custom", kategori: line.category }, cfg.value);
			state.createForm.qty = line.qty;
			state.createForm.tanggal_target = line.due_date || "";
		}

		function pickReadyModel(itemCode) {
			const found = state.readyModels.find((m) => m.item_code === itemCode);
			if (!found) return;
			state.createForm.item_code = found.item_code;
			state.createForm.model = found.model;
			state.createForm.kategori = found.kategori === "Dipan" ? "Dipan" : "Sofa";
			state.createForm.satuan = C.SATUAN_ORDER.includes(found.satuan)
				? found.satuan
				: C.defaultSatuanFor({ jenis: "Ready Stock", kategori: state.createForm.kategori }, cfg.value);
			if (found.kain) state.createForm.kain = found.kain;
			if (found.warna) state.createForm.warna = found.warna;
		}

		function pickMaterial(itemCode) {
			const found = state.materials.find((m) => m.item_code === itemCode);
			if (!found) return;
			state.createForm.kain = found.kain || found.label;
			if (found.warna) state.createForm.warna = found.warna;
		}

		function onReadyKategoriChange() {
			state.createForm.satuan = C.defaultSatuanFor(
				{ jenis: state.createForm.jenis, kategori: state.createForm.kategori },
				cfg.value,
			);
		}

		async function onPickPhoto(ev, target) {
			const file = ev.target?.files?.[0];
			if (!file) return;
			state.sheetError = "";
			try {
				const dataUrl = await api.fileToDataUrl(file);
				target.foto_data_url = dataUrl;
			} catch (err) {
				state.sheetError = err.message;
			}
		}

		async function submitCreateOrder() {
			state.sheetError = "";
			const f = state.createForm;
			const check = C.validateOrderForm(f, {
				sourceQty: f.sourceQty,
				requirePic: requirePicSelect.value,
				wajibFotoReferensi: cfg.value.wajibFotoReferensi,
			});
			if (!check.ok) {
				state.sheetError = check.error;
				return;
			}
			const payload = f.jenis === "Custom"
				? {
					jenis: "Custom",
					sales_order: f.sales_order,
					sales_order_item: f.sales_order_item,
					satuan: f.satuan,
					qty: check.qty,
					pic: f.pic || undefined,
					foto_data_url: f.foto_data_url || undefined,
				}
				: {
					jenis: "Ready Stock",
					kategori: f.kategori,
					model: f.model.trim(),
					item_code: f.item_code || undefined,
					kain: f.kain.trim(),
					warna: f.warna.trim(),
					spesifikasi: f.spesifikasi.trim(),
					satuan: f.satuan,
					qty: check.qty,
					tanggal_target: f.tanggal_target || undefined,
					pic: f.pic || undefined,
					foto_data_url: f.foto_data_url || undefined,
				};
			state.busy = true;
			try {
				const detail = await api.createOrder(payload);
				state.orderDetail = detail;
				state.sheet = "order";
				showToast(`Kartu ${detail.name} dibuat.`);
				await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
				if (isUncertainError(err)) loadBoard().catch(() => {});
			} finally {
				state.busy = false;
			}
		}

		function openMaterialSheet() {
			if (!state.orderDetail) return;
			state.sheetError = "";
			state.materialForm.bahan_status = state.orderDetail.bahan_status || "Siap";
			state.materialForm.catatan = state.orderDetail.bahan_catatan || "";
			state.sheet = "material";
		}

		async function submitMaterial() {
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.setMaterial({
					pesanan: state.orderDetail.name,
					bahan_status: state.materialForm.bahan_status,
					catatan: state.materialForm.catatan.trim(),
				});
				state.sheet = "order";
				showToast("Status bahan diperbarui.");
				await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openAssignSheet() {
			if (!state.orderDetail) return;
			state.sheetError = "";
			state.assignForm.tukang = eligibleTukangForOrder.value[0]?.name || "";
			state.assignForm.qty = state.orderDetail.kategori === "Sofa" && cfg.value.satuTukangPerSofa
				? state.orderDetail.qty
				: Math.max(1, state.orderDetail.qty_belum_ditugaskan || 1);
			state.assignForm.tarif = 0;
			state.assignForm.ekstra = [];
			state.assignForm.overflowWarning = "";
			state.sheet = "assign";
		}

		function addEkstraRow() {
			state.assignForm.ekstra.push({ uraian: "", satuan: "Buah", qty: 1, tarif: 0 });
		}

		function removeEkstraRow(idx) {
			state.assignForm.ekstra.splice(idx, 1);
		}

		async function submitAssign(allowOverflow = false) {
			if (!state.assignForm.tukang) {
				state.sheetError = "Pilih tukang terlebih dahulu.";
				return;
			}
			const qty = Number(state.assignForm.qty);
			if (!Number.isInteger(qty) || qty <= 0) {
				state.sheetError = "Jumlah penugasan harus bilangan bulat lebih dari 0.";
				return;
			}
			const ekstra = [];
			for (const row of state.assignForm.ekstra) {
				if (!row.uraian.trim()) {
					state.sheetError = "Isi uraian pada setiap baris ekstra.";
					return;
				}
				const eq = Number(row.qty);
				if (!Number.isInteger(eq) || eq <= 0) {
					state.sheetError = "Jumlah ekstra harus bilangan bulat lebih dari 0.";
					return;
				}
				ekstra.push({
					uraian: row.uraian.trim(),
					satuan: row.satuan,
					qty: eq,
					tarif: Number(row.tarif || 0),
				});
			}
			state.busy = true;
			state.sheetError = "";
			try {
				if (allowOverflow) {
					// Contract requires a fresh client_key after capacity-overflow confirmation.
					api.resetClientKey(`assign:${state.orderDetail.name}`);
				}
				state.orderDetail = await api.assignOrder({
					pesanan: state.orderDetail.name,
					tukang: state.assignForm.tukang,
					qty,
					tarif: Number(state.assignForm.tarif || 0),
					ekstra,
					izinkan_lebih: allowOverflow ? 1 : 0,
				});
				state.assignForm.overflowWarning = "";
				state.sheet = "order";
				showToast("Tugas berhasil diberikan.");
				await loadBoard();
			} catch (err) {
				if (!allowOverflow && C.isCapacityOverflowError(err.message)) {
					state.assignForm.overflowWarning = err.message;
				} else {
					state.sheetError = err.message;
					if (isUncertainError(err)) {
						refreshOrderQuiet(state.orderDetail?.name);
						loadBoard().catch(() => {});
					}
				}
			} finally {
				state.busy = false;
			}
		}

		function openWithdrawSheet(tugas) {
			state.activeAssignment = tugas;
			state.withdrawForm.alasan = "";
			state.sheetError = "";
			state.sheet = "withdraw";
		}

		async function submitWithdraw() {
			if (!state.withdrawForm.alasan.trim()) {
				state.sheetError = "Isi alasan penarikan tugas.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.withdrawAssignment({
					pesanan: state.orderDetail.name,
					penugasan: state.activeAssignment.penugasan,
					alasan: state.withdrawForm.alasan.trim(),
				});
				state.sheet = "order";
				showToast("Tugas ditarik.");
				await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openRatesSheet(orderObj = state.orderDetail) {
			if (!orderObj) return;
			state.orderDetail = orderObj;
			const rows = [];
			for (const p of orderObj.penugasan || []) {
				for (const b of p.baris || []) {
					rows.push({
						baris: b.baris,
						tukang_nama: p.tukang_nama,
						jenis: b.jenis,
						uraian: b.uraian,
						satuan: b.satuan,
						qty: b.qty,
						tarif: Number(b.tarif || 0),
					});
				}
			}
			state.ratesForm.rows = rows;
			state.sheetError = "";
			state.sheet = "rates";
		}

		async function openRatesForOrderName(pesananName) {
			state.busy = true;
			try {
				const detail = await api.getOrder(pesananName);
				openRatesSheet(detail);
			} catch (err) {
				showToast(err.message);
			} finally {
				state.busy = false;
			}
		}

		async function submitRates() {
			const tarif = [];
			for (const r of state.ratesForm.rows) {
				const val = Number(r.tarif);
				if (!Number.isFinite(val) || val < 0) {
					state.sheetError = `Tarif untuk ${r.uraian} tidak valid.`;
					return;
				}
				if (val > 0) tarif.push({ baris: r.baris, tarif: val });
			}
			if (!tarif.length) {
				state.sheetError = "Isi minimal satu tarif lebih dari 0.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.setRates({
					pesanan: state.orderDetail.name,
					tarif,
				});
				state.sheet = "order";
				showToast("Tarif diperbarui.");
				if (state.tab === "rekap") await loadRekap();
				else if (state.tab === "papan") await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openDelegateSheet() {
			if (!state.orderDetail) return;
			state.delegateForm.pic = state.orderDetail.pic || state.manajer[0]?.user || "";
			state.delegateForm.alasan = "";
			state.sheetError = "";
			state.sheet = "delegate";
		}

		async function submitDelegate() {
			if (!state.delegateForm.pic) {
				state.sheetError = "Pilih PIC baru.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.delegateOrder({
					pesanan: state.orderDetail.name,
					pic: state.delegateForm.pic,
					alasan: state.delegateForm.alasan.trim(),
				});
				state.sheet = "order";
				showToast("PIC kartu dialihkan.");
				await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openCancelOrderSheet() {
			if (!state.orderDetail) return;
			state.cancelOrderForm.alasan = "";
			state.sheetError = "";
			state.sheet = "cancelOrder";
		}

		async function submitCancelOrder() {
			if (!state.cancelOrderForm.alasan.trim()) {
				state.sheetError = "Isi alasan pembatalan kartu.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.cancelOrder({
					pesanan: state.orderDetail.name,
					alasan: state.cancelOrderForm.alasan.trim(),
				});
				closeSheet();
				showToast("Kartu dibatalkan.");
				await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		// --- ACC & Penerimaan ---

		function remainingReportRow(row) {
			return Math.max(0, Number(row.qty || 0) - Number(row.qty_diterima || 0) - Number(row.qty_dikembalikan || 0));
		}

		function openAcceptSheet(report) {
			state.activeReport = report;
			const qtyMap = {};
			for (const row of report.hasil || []) {
				qtyMap[row.baris] = remainingReportRow(row);
			}
			state.acceptForm.qtyMap = qtyMap;
			state.acceptForm.catatan = "";
			state.sheetError = "";
			state.sheet = "accept";
		}

		async function submitAccept(acceptAll = false) {
			state.sheetError = "";
			let hasilPayload = null;
			if (!acceptAll) {
				const check = C.validateAcceptQty(state.activeReport, state.acceptForm.qtyMap);
				if (!check.ok) {
					state.sheetError = check.error;
					return;
				}
				hasilPayload = check.hasil;
			}
			state.busy = true;
			try {
				await api.acceptResult({
					laporan: state.activeReport.name,
					hasil: hasilPayload,
					catatan: state.acceptForm.catatan.trim(),
				});
				closeSheet();
				showToast("Hasil kerja diterima.");
				if (state.tab === "acc") await loadAcc();
				else await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
				if (isUncertainError(err)) {
					(state.tab === "acc" ? loadAcc() : loadBoard()).catch(() => {});
				}
			} finally {
				state.busy = false;
			}
		}

		function openReturnReportSheet(report) {
			state.activeReport = report;
			state.returnForm.alasan = "";
			state.sheetError = "";
			state.sheet = "returnReport";
		}

		async function submitReturnReport() {
			if (!state.returnForm.alasan.trim()) {
				state.sheetError = "Isi alasan pengembalian laporan.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				await api.returnReport({
					laporan: state.activeReport.name,
					alasan: state.returnForm.alasan.trim(),
				});
				closeSheet();
				showToast("Laporan dikembalikan ke tukang.");
				if (state.tab === "acc") await loadAcc();
				else await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openCancelReceiptSheet(receipt) {
			state.activeReceipt = receipt;
			state.cancelReceiptForm.alasan = "";
			state.sheetError = "";
			state.sheet = "cancelReceipt";
		}

		async function submitCancelReceipt() {
			if (!state.cancelReceiptForm.alasan.trim()) {
				state.sheetError = "Isi alasan pembatalan penerimaan.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.orderDetail = await api.cancelReceipt({
					penerimaan: state.activeReceipt.name,
					alasan: state.cancelReceiptForm.alasan.trim(),
				});
				state.sheet = "order";
				showToast("Penerimaan dibatalkan; jumlah kembali menunggu ACC.");
				if (state.tab === "acc") await loadAcc();
				else if (state.tab === "papan") await loadBoard();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		// --- Rekap & Dana ---

		async function refreshRecapPreview() {
			state.busy = true;
			state.error = "";
			try {
				state.recapPreview = await api.previewRecap(state.recapDate);
			} catch (err) {
				state.error = err.message;
			} finally {
				state.busy = false;
			}
		}

		async function submitCreateRecap() {
			if (!state.recapDate) {
				state.error = `Pilih tanggal ${cfg.value.hariPembayaran}.`;
				return;
			}
			state.busy = true;
			state.error = "";
			try {
				const detail = await api.createRecap({ tanggal: state.recapDate });
				state.recapDetail = detail;
				state.sheet = "recapDetail";
				showToast(`Rekap ${detail.name} dibuat.`);
				await loadRekap();
			} catch (err) {
				state.error = err.message;
				if (isUncertainError(err)) loadRekap().catch(() => {});
			} finally {
				state.busy = false;
			}
		}

		async function openRecapDetail(rekapName) {
			state.busy = true;
			state.sheetError = "";
			try {
				state.recapDetail = await api.getRecap(rekapName);
				state.sheet = "recapDetail";
			} catch (err) {
				showToast(err.message);
			} finally {
				state.busy = false;
			}
		}

		async function submitRequestFunds() {
			state.busy = true;
			state.sheetError = "";
			try {
				state.recapDetail = await api.requestFunds({ rekap: state.recapDetail.name });
				showToast("Dana diajukan ke Accounting.");
				await loadRekap();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openCancelRecapSheet() {
			state.cancelRecapForm.alasan = "";
			state.sheetError = "";
			state.sheet = "cancelRecap";
		}

		async function submitCancelRecap() {
			if (!state.cancelRecapForm.alasan.trim()) {
				state.sheetError = "Isi alasan pembatalan rekap.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.recapDetail = await api.cancelRecap({
					rekap: state.recapDetail.name,
					alasan: state.cancelRecapForm.alasan.trim(),
				});
				state.sheet = "recapDetail";
				showToast("Rekap dibatalkan.");
				await loadRekap();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openRecordFundsSheet() {
			state.recordFundsForm.jumlah = Number(state.recapDetail.sisa_dana || 0);
			state.recordFundsForm.penerima = "";
			state.recordFundsForm.metode = cfg.value.metodeBayarOpsi[0] || "";
			state.recordFundsForm.referensi = "";
			state.recordFundsForm.catatan = "";
			state.sheetError = "";
			state.sheet = "recordFunds";
		}

		async function submitRecordFunds() {
			const jumlah = Number(state.recordFundsForm.jumlah);
			if (!Number.isFinite(jumlah) || jumlah <= 0) {
				state.sheetError = "Jumlah dana harus lebih dari 0.";
				return;
			}
			if (jumlah > Number(state.recapDetail.sisa_dana || 0)) {
				state.sheetError = `Dana melebihi sisa pengajuan (${C.formatRupiah(state.recapDetail.sisa_dana)}).`;
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.recapDetail = await api.recordFunds({
					rekap: state.recapDetail.name,
					jumlah,
					penerima: state.recordFundsForm.penerima || undefined,
					metode: state.recordFundsForm.metode,
					referensi: state.recordFundsForm.referensi.trim(),
					catatan: state.recordFundsForm.catatan.trim(),
				});
				state.sheet = "recapDetail";
				showToast("Penyerahan dana dicatat.");
				await loadRekap();
			} catch (err) {
				state.sheetError = err.message;
				if (isUncertainError(err)) {
					refreshRecapQuiet(state.recapDetail?.name);
					loadRekap().catch(() => {});
				}
			} finally {
				state.busy = false;
			}
		}

		function openPayTukangSheet(slip) {
			state.activeSlip = slip;
			const maxPay = Math.min(Number(slip.sisa || 0), Number(state.recapDetail.dana_dipegang || 0));
			state.payTukangForm.jumlah = maxPay;
			state.payTukangForm.metode = cfg.value.metodeBayarOpsi[0] || "Tunai";
			state.payTukangForm.penerima = slip.tukang_nama || "";
			state.payTukangForm.referensi = "";
			state.payTukangForm.catatan = "";
			state.sheetError = "";
			state.sheet = "payTukang";
		}

		async function submitPayTukang() {
			const check = C.validatePayTukang({
				jumlah: state.payTukangForm.jumlah,
				sisa: state.activeSlip.sisa,
				danaDipegang: state.recapDetail.dana_dipegang,
				penerima: state.payTukangForm.penerima,
				metode: state.payTukangForm.metode,
			});
			if (!check.ok) {
				state.sheetError = check.error;
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				state.recapDetail = await api.payTukang({
					slip: state.activeSlip.name,
					jumlah: check.jumlah,
					metode: state.payTukangForm.metode,
					penerima: state.payTukangForm.penerima.trim(),
					referensi: state.payTukangForm.referensi.trim(),
					catatan: state.payTukangForm.catatan.trim(),
				});
				state.sheet = "recapDetail";
				showToast(`Pembayaran ke ${state.activeSlip.tukang_nama} dicatat.`);
				await loadRekap();
			} catch (err) {
				state.sheetError = err.message;
				if (isUncertainError(err)) {
					refreshRecapQuiet(state.recapDetail?.name);
					loadRekap().catch(() => {});
				}
			} finally {
				state.busy = false;
			}
		}

		// --- Tukang actions ---

		async function changeStage(card, tugas, tahap) {
			if (tugas.tahap === tahap) return;
			state.busy = true;
			state.error = "";
			try {
				await api.setStage({ pesanan: card.name, penugasan: tugas.penugasan, tahap });
				showToast(`Tahap diperbarui ke ${tahap}.`);
				await loadTugas();
			} catch (err) {
				state.error = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openReportIssueSheet(card, tugas) {
			state.orderDetail = card;
			state.activeAssignment = tugas;
			state.issueForm.kendala_jenis = (state.boot?.pilihan?.kendala_jenis || ["Bahan"])[0];
			state.issueForm.kendala = "";
			state.sheetError = "";
			state.sheet = "reportIssue";
		}

		async function submitReportIssue() {
			if (!state.issueForm.kendala.trim()) {
				state.sheetError = "Jelaskan kendala yang dihadapi.";
				return;
			}
			state.busy = true;
			state.sheetError = "";
			try {
				await api.reportIssue({
					pesanan: state.orderDetail.name,
					penugasan: state.activeAssignment.penugasan,
					kendala_jenis: state.issueForm.kendala_jenis,
					kendala: state.issueForm.kendala.trim(),
				});
				closeSheet();
				showToast("Kendala dilaporkan.");
				await loadTugas();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openResolveIssueSheet(card, tugas) {
			state.orderDetail = card;
			state.activeAssignment = tugas;
			state.resolveForm.catatan = "";
			state.sheetError = "";
			state.sheet = "resolveIssue";
		}

		async function submitResolveIssue() {
			state.busy = true;
			state.sheetError = "";
			try {
				const res = await api.resolveIssue({
					pesanan: state.orderDetail.name,
					penugasan: state.activeAssignment.penugasan,
					catatan: state.resolveForm.catatan.trim(),
				});
				showToast("Kendala ditandai selesai.");
				if (state.mode === "tukang") {
					closeSheet();
					await loadTugas();
				} else {
					state.orderDetail = res;
					state.sheet = "order";
					await loadBoard();
				}
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		function openReportResultSheet(card, tugas) {
			state.orderDetail = card;
			state.activeAssignment = tugas;
			const qtyMap = {};
			for (const b of tugas.baris || []) {
				qtyMap[b.baris] = Number(b.qty_sisa || 0);
			}
			state.reportResultForm.qtyMap = qtyMap;
			state.reportResultForm.catatan = "";
			state.reportResultForm.foto_data_url = "";
			state.sheetError = "";
			state.sheet = "reportResult";
		}

		async function submitReportResult() {
			state.sheetError = "";
			const check = C.validateReportQty(state.activeAssignment.baris || [], state.reportResultForm.qtyMap);
			if (!check.ok) {
				state.sheetError = check.error;
				return;
			}
			if (cfg.value.wajibFotoHasil && !state.reportResultForm.foto_data_url) {
				state.sheetError = "Foto hasil wajib dilampirkan sesuai pengaturan.";
				return;
			}
			state.busy = true;
			try {
				await api.reportResult({
					pesanan: state.orderDetail.name,
					penugasan: state.activeAssignment.penugasan,
					hasil: check.hasil,
					catatan: state.reportResultForm.catatan.trim(),
					foto_data_url: state.reportResultForm.foto_data_url || undefined,
				});
				closeSheet();
				showToast("Laporan hasil terkirim untuk diperiksa penerima hasil.");
				await loadTugas();
			} catch (err) {
				state.sheetError = err.message;
				if (isUncertainError(err)) loadTugas().catch(() => {});
			} finally {
				state.busy = false;
			}
		}

		// --- Tukang master & settings ---

		function openTukangSheet(existing = null) {
			const kap = { Set: "", Dudukan: "", Unit: "", Buah: "" };
			if (existing) {
				for (const b of existing.beban || []) {
					if (b.kapasitas != null) kap[b.satuan] = String(b.kapasitas);
				}
			}
			Object.assign(state.tukangForm, {
				name: existing?.name || null,
				nama: existing?.nama || "",
				user: existing?.user || "",
				aktif: existing ? Boolean(existing.aktif) : true,
				bisa_sofa: existing ? Boolean(existing.bisa_sofa) : true,
				bisa_dipan: existing ? Boolean(existing.bisa_dipan) : false,
				catatan: existing?.catatan || "",
				kapasitas: kap,
			});
			state.sheetError = "";
			state.sheet = "editTukang";
		}

		async function submitSaveTukang() {
			if (!state.tukangForm.nama.trim() || !state.tukangForm.user.trim()) {
				state.sheetError = "Isi nama tukang dan akun pengguna.";
				return;
			}
			const kapasitas = [];
			for (const satuan of C.SATUAN_ORDER) {
				const raw = String(state.tukangForm.kapasitas[satuan] ?? "").trim();
				if (raw !== "") {
					const num = Number(raw);
					if (!Number.isInteger(num) || num <= 0) {
						state.sheetError = `Kapasitas ${satuan} harus bilangan bulat lebih dari 0.`;
						return;
					}
					kapasitas.push({ satuan, kapasitas: num });
				}
			}
			state.busy = true;
			state.sheetError = "";
			try {
				await api.saveTukang({
					name: state.tukangForm.name || undefined,
					nama: state.tukangForm.nama.trim(),
					user: state.tukangForm.user.trim(),
					aktif: state.tukangForm.aktif ? 1 : 0,
					bisa_sofa: state.tukangForm.bisa_sofa ? 1 : 0,
					bisa_dipan: state.tukangForm.bisa_dipan ? 1 : 0,
					kapasitas,
					catatan: state.tukangForm.catatan.trim(),
				});
				closeSheet();
				showToast("Profil tukang disimpan.");
				await loadAkun();
			} catch (err) {
				state.sheetError = err.message;
			} finally {
				state.busy = false;
			}
		}

		async function submitOperationalSettings() {
			state.settingsNotice = "";
			state.busy = true;
			try {
				const prevHari = cfg.value.hariPembayaran;
				const payload = {
					hari_pembayaran: state.settingsForm.hari_pembayaran.trim(),
					jam_tutup_rekap: state.settingsForm.jam_tutup_rekap.trim(),
					perlakuan_laporan_terlambat: state.settingsForm.perlakuan_laporan_terlambat.trim(),
					satu_tukang_per_sofa: state.settingsForm.satu_tukang_per_sofa ? 1 : 0,
					wajib_foto_referensi: state.settingsForm.wajib_foto_referensi ? 1 : 0,
					wajib_foto_hasil: state.settingsForm.wajib_foto_hasil ? 1 : 0,
					satuan_default_sofa_promo: state.settingsForm.satuan_default_sofa_promo,
					satuan_default_sofa_custom: state.settingsForm.satuan_default_sofa_custom,
					satuan_default_dipan: state.settingsForm.satuan_default_dipan,
					daftar_tahap_kerja: state.settingsForm.daftar_tahap_kerja.split(/[\n,]/).map((s) => s.trim()).filter(Boolean),
					daftar_metode_bayar: state.settingsForm.daftar_metode_bayar.split(/[\n,]/).map((s) => s.trim()).filter(Boolean),
				};
				await api.updateSettings(payload);
				const freshBoot = await api.getBoot();
				state.boot = freshBoot;
				syncSettingsForm();
				if (cfg.value.hariPembayaran !== prevHari || !state.recapDate) {
					state.recapDate = defaultRecapDate(freshBoot);
					state.recapPreview = null;
				}
				showToast("Pengaturan operasional disimpan.");
			} catch (err) {
				if (err.status === 404 || /not found|tidak ditemukan|has no attribute/i.test(err.message || "")) {
					state.settingsNotice = "Penyimpanan pengaturan langsung di portal belum aktif di server ini. Gunakan tombol 'Buka di Inkasakti Theme' di atas untuk mengubah pengaturan.";
				} else {
					state.settingsNotice = err.message;
				}
			} finally {
				state.busy = false;
			}
		}

		onMounted(() => {
			window.addEventListener("keydown", onKeydown);
			window.addEventListener("hashchange", onHashChange);
			if (state.authState !== "guest") {
				bootstrap();
			} else {
				state.loading = false;
			}
		});

		onUnmounted(() => {
			window.removeEventListener("keydown", onKeydown);
			window.removeEventListener("hashchange", onHashChange);
			clearTimeout(toastTimer);
		});

		return {
			C,
			MODE_LABELS,
			state,
			scrimRef,
			cfg,
			roles,
			modes,
			tabs,
			canAcc,
			canManage,
			canAccounting,
			isOrderPic,
			requirePicSelect,
			customLinesByKey,
			filteredCustomLines,
			boardColumns,
			kpi,
			eligibleTukangForOrder,
			toggleTheme,
			switchMode,
			selectTab,
			loadTab,
			loadAcc,
			loadTugas,
			loadAkun,
			submitLogin,
			doLogout,
			closeSheet,
			openOrder,
			openCreateSheet,
			onCreateJenisChange,
			pickCustomLine,
			pickReadyModel,
			pickMaterial,
			onReadyKategoriChange,
			onPickPhoto,
			submitCreateOrder,
			openMaterialSheet,
			submitMaterial,
			openAssignSheet,
			addEkstraRow,
			removeEkstraRow,
			submitAssign,
			openWithdrawSheet,
			submitWithdraw,
			openRatesSheet,
			openRatesForOrderName,
			submitRates,
			openDelegateSheet,
			submitDelegate,
			openCancelOrderSheet,
			submitCancelOrder,
			remainingReportRow,
			openAcceptSheet,
			submitAccept,
			openReturnReportSheet,
			submitReturnReport,
			openCancelReceiptSheet,
			submitCancelReceipt,
			refreshRecapPreview,
			submitCreateRecap,
			openRecapDetail,
			submitRequestFunds,
			openCancelRecapSheet,
			submitCancelRecap,
			openRecordFundsSheet,
			submitRecordFunds,
			openPayTukangSheet,
			submitPayTukang,
			changeStage,
			openReportIssueSheet,
			submitReportIssue,
			openResolveIssueSheet,
			submitResolveIssue,
			openReportResultSheet,
			submitReportResult,
			openTukangSheet,
			submitSaveTukang,
			submitOperationalSettings,
		};
	},
	template: `
	<div v-if="state.authState === 'guest'" class="login">
		<form class="card login-card" @submit.prevent="submitLogin">
			<img class="login-mark" src="/assets/inkasakti_theme/brand/mark.svg" alt="Inkasakti" />
			<div class="stack">
				<h1>Pesanan Inkasakti</h1>
				<p class="muted">Masuk dengan akun ERP Inkasakti untuk mengelola pesanan, ACC hasil, atau upah borongan.</p>
			</div>
			<div v-if="state.authError" class="notice notice-danger" role="alert">{{ state.authError }}</div>
			<div class="field">
				<label class="field-label" for="login-usr">Email atau pengguna</label>
				<input id="login-usr" v-model="state.loginUsr" type="text" autocomplete="username" required />
			</div>
			<div class="field">
				<label class="field-label" for="login-pwd">Kata sandi</label>
				<input id="login-pwd" v-model="state.loginPwd" type="password" autocomplete="current-password" required />
			</div>
			<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">
				{{ state.busy ? 'Memproses...' : 'Masuk' }}
			</button>
		</form>
	</div>

	<div v-else-if="state.authState === 'denied'" class="login">
		<div class="card login-card">
			<img class="login-mark" src="/assets/inkasakti_theme/brand/mark.svg" alt="Inkasakti" />
			<h1>Akses Pesanan Belum Aktif</h1>
			<div class="notice notice-danger" role="alert">{{ state.authError || 'Akun ini belum memiliki peran Pesanan.' }}</div>
			<p class="muted">Hubungi Manajer Pesanan atau System Manager untuk mengaktifkan role Manajer Pesanan, Tukang Borongan, atau Accounting Pesanan.</p>
			<div class="row">
				<a class="btn" href="/app">Buka ERP Desk</a>
				<button class="btn btn-danger" type="button" @click="doLogout" :disabled="state.busy">Keluar</button>
			</div>
		</div>
	</div>

	<div v-else class="shell">
		<header class="app-header">
			<div class="header-brand">
				<img class="header-mark" src="/assets/inkasakti_theme/brand/mark.svg" alt="" />
				<span class="header-title">Pesanan Inkasakti</span>
			</div>
			<div class="header-actions">
				<label v-if="modes.length > 1" class="sr-only" for="mode-switch">Mode tampilan</label>
				<select
					v-if="modes.length > 1"
					id="mode-switch"
					class="mode-select"
					:value="state.mode"
					@change="switchMode($event.target.value)"
				>
					<option v-for="m in modes" :key="m" :value="m">{{ MODE_LABELS[m] || m }}</option>
				</select>
				<button class="btn btn-dark btn-icon" type="button" @click="toggleTheme" :aria-label="state.theme === 'dark' ? 'Gunakan tema terang' : 'Gunakan tema gelap'">
					<IkIcon :name="state.theme === 'dark' ? 'sun' : 'moon'" />
				</button>
				<button class="btn btn-dark btn-icon" type="button" @click="loadTab()" :disabled="state.loading" aria-label="Muat ulang data">
					<IkIcon name="refresh-cw" />
				</button>
			</div>
		</header>

		<main class="content">
			<div v-if="state.error" class="notice notice-danger" role="alert">{{ state.error }}</div>
			<p v-if="state.loading && !state.boot" class="empty">Memuat aplikasi Pesanan...</p>

			<!-- ==================== PAPAN (MANAJER) ==================== -->
			<section v-if="state.boot && state.tab === 'papan'" class="stack-lg">
				<div class="page-head">
					<div>
						<h1 class="page-title">Papan Produksi</h1>
						<p class="muted">Pantau antrean, bahan, kapasitas tukang, dan status upah.</p>
					</div>
					<button class="btn btn-primary" type="button" @click="openCreateSheet">
						<IkIcon name="plus" /> Buat Kartu
					</button>
				</div>

				<div class="kpi-grid">
					<div class="kpi-card kpi-card-primary">
						<span class="kpi-label">Menunggu ACC</span>
						<span class="kpi-val">{{ kpi.menungguAcc }}</span>
					</div>
					<div class="kpi-card kpi-card-night">
						<span class="kpi-label">Dikerjakan</span>
						<span class="kpi-val">{{ kpi.dikerjakan }}</span>
					</div>
					<div class="kpi-card">
						<span class="kpi-label">Antrean</span>
						<span class="kpi-val">{{ kpi.antrean }}</span>
					</div>
					<div class="kpi-card">
						<span class="kpi-label">Kendala Aktif</span>
						<span class="kpi-val">{{ kpi.kendala }}</span>
					</div>
				</div>

				<div v-if="state.tukang.length" class="stack">
					<div class="row-between">
						<h2 class="section-title">Kapasitas Tukang</h2>
						<span class="muted xs">Beban dihitung terpisah per satuan</span>
					</div>
					<div class="cap-strip">
						<div v-for="t in state.tukang" :key="t.name" class="cap-card">
							<div class="row-between">
								<span class="cap-name">{{ t.nama }}</span>
								<span v-if="C.formatLoadLines(t).penuh" class="chip chip-danger">Penuh</span>
								<span v-else-if="C.formatLoadLines(t).hampirKosong" class="chip chip-info">Hampir kosong</span>
							</div>
							<div class="row">
								<span v-if="t.bisa_sofa" class="chip chip-neutral">Sofa</span>
								<span v-if="t.bisa_dipan" class="chip chip-neutral">Dipan</span>
								<span class="muted xs num">{{ t.tugas_aktif }} tugas</span>
							</div>
							<div class="cap-lines">
								<span
									v-for="line in C.formatLoadLines(t).lines"
									:key="line.satuan"
									class="chip num"
									:class="line.penuh ? 'chip-danger' : 'chip-neutral'"
								>{{ line.text }}</span>
								<span v-if="!C.formatLoadLines(t).lines.length" class="muted xs">Belum ada beban</span>
							</div>
						</div>
					</div>
				</div>

				<div class="filters">
					<div class="segmented" role="group" aria-label="Filter jenis pesanan">
						<button
							v-for="seg in ['Semua', 'Custom', 'Ready Stock', 'Kendala']"
							:key="seg"
							type="button"
							:class="{ on: state.boardSegment === seg }"
							@click="state.boardSegment = seg"
						>{{ seg }}</button>
					</div>
					<div class="filter-row">
						<input
							v-model="state.boardSearch"
							type="search"
							placeholder="Cari kartu, model, kain, SO, atau pelanggan..."
							aria-label="Cari kartu produksi"
						/>
						<select v-model="state.boardTukang" aria-label="Filter tukang">
							<option value="">Semua tukang</option>
							<option v-for="t in state.tukang" :key="t.name" :value="t.name">{{ t.nama }}</option>
						</select>
						<select v-model="state.boardPic" aria-label="Filter PIC">
							<option value="">Semua PIC</option>
							<option v-for="m in state.manajer" :key="m.user" :value="m.user">{{ m.full_name }}</option>
						</select>
					</div>
				</div>

				<div class="board-grid">
					<div v-for="col in boardColumns" :key="col.status" class="board-col">
						<div class="col-head">
							<span class="col-title">{{ col.status }}</span>
							<span class="col-count">{{ col.cards.length }}</span>
						</div>
						<p v-if="!col.cards.length" class="card empty xs">Kosong</p>
						<div
							v-for="card in col.cards"
							:key="card.name"
							class="card order-card card-click"
							:class="{ 'order-card-issue': card.ada_kendala }"
							role="button"
							tabindex="0"
							@click="openOrder(card.name)"
							@keydown.enter.self.prevent="openOrder(card.name)"
							@keydown.space.self.prevent="openOrder(card.name)"
						>
							<div class="row-between">
								<span class="order-code">{{ card.name }}</span>
								<div class="row">
									<span class="chip chip-neutral">{{ card.jenis }}</span>
									<span class="chip chip-neutral">{{ card.kategori }}</span>
								</div>
							</div>
							<div class="row-start">
								<div class="stack" style="flex: 1; min-width: 0;">
									<span class="order-model">{{ card.model }}</span>
									<span v-if="card.kain || card.warna" class="muted xs">{{ [card.kain, card.warna].filter(Boolean).join(' · ') }}</span>
									<span v-if="card.sales_order" class="muted xs num">
										SO: {{ card.sales_order }}{{ card.customer ? ' · ' + card.customer : '' }}
									</span>
									<span v-if="customLinesByKey.get(card.sales_order_item)?.dp_total != null" class="muted xs num">
										DP: {{ C.formatRupiah(customLinesByKey.get(card.sales_order_item).dp_total) }}
										<template v-if="customLinesByKey.get(card.sales_order_item)?.customer_balance != null">
											· Sisa: {{ C.formatRupiah(customLinesByKey.get(card.sales_order_item).customer_balance) }}
										</template>
									</span>
								</div>
								<img
									v-if="C.safeLocalUrl(card.foto_url)"
									class="order-thumb"
									:src="C.safeLocalUrl(card.foto_url)"
									:alt="'Foto ' + card.model"
								/>
							</div>
							<div class="row">
								<span class="chip" :class="'chip-' + C.bahanStatusTone(card.bahan_status)">Bahan: {{ card.bahan_status }}</span>
								<span class="chip" :class="'chip-' + C.wageStatusTone(card.status_upah)">Upah: {{ card.status_upah }}</span>
								<span v-if="card.ada_kendala" class="chip chip-danger">Kendala</span>
							</div>
							<div class="qty-bar">
								<div><span>Tugas</span><strong>{{ card.qty_ditugaskan }}/{{ card.qty }}</strong></div>
								<div><span>Lapor</span><strong>{{ card.qty_dilaporkan }}</strong></div>
								<div><span>ACC</span><strong>{{ card.qty_diterima }}</strong></div>
								<div><span>Sisa</span><strong>{{ card.qty_sisa }} {{ card.satuan }}</strong></div>
							</div>
							<div class="row-between muted xs">
								<span>PIC: {{ card.pic_nama || card.pic }}</span>
								<span class="num">Target: {{ C.formatDate(card.tanggal_target) }}</span>
							</div>
							<div v-if="card.sales_order" class="row-between xs" @click.stop>
								<a :href="customLinesByKey.get(card.sales_order_item)?.delivery_url || '/delivery'">Buka Pengiriman (/delivery)</a>
							</div>
						</div>
					</div>
				</div>
			</section>

			<!-- ==================== ACC HASIL (MANAJER / PENERIMA HASIL) ==================== -->
			<section v-if="state.boot && state.tab === 'acc'" class="stack-lg">
				<div class="page-head">
					<div>
						<h1 class="page-title">ACC Hasil Kerja</h1>
						<p class="muted">Verifikasi laporan hasil tukang penuh atau sebagian sebelum masuk rekap upah.</p>
					</div>
				</div>

				<div v-if="!canAcc" class="notice notice-info">
					Anda dapat melihat daftar laporan. Keputusan ACC hanya dapat dilakukan oleh Penerima Hasil yang ditunjuk di Pengaturan Pesanan.
				</div>

				<div class="segmented" role="group" aria-label="Filter status laporan">
					<button
						type="button"
						:class="{ on: state.reportStatusFilter === 'Menunggu' }"
						@click="state.reportStatusFilter = 'Menunggu'; loadAcc()"
					>Menunggu ({{ state.pendingReportsCount }})</button>
					<button
						type="button"
						:class="{ on: state.reportStatusFilter === '' }"
						@click="state.reportStatusFilter = ''; loadAcc()"
					>Semua (100 terbaru)</button>
				</div>

				<p v-if="!state.reports.length && !state.loading" class="card empty">Tidak ada laporan pada filter ini.</p>

				<div v-for="rep in state.reports" :key="rep.name" class="card">
					<div class="row-between">
						<div>
							<span class="order-code">{{ rep.name }} · {{ rep.pesanan }}</span>
							<h3>{{ rep.model }} ({{ rep.kategori }})</h3>
						</div>
						<span class="chip" :class="'chip-' + C.reportStatusTone(rep.status)">{{ rep.status }}</span>
					</div>
					<p class="muted xs">Tukang: <strong>{{ rep.tukang_nama }}</strong> · Dilaporkan {{ C.formatDateTime(rep.dilaporkan_pada) }}</p>
					<p v-if="rep.catatan" class="xs">Catatan tukang: {{ rep.catatan }}</p>
					<p v-if="rep.alasan" class="notice notice-danger xs">Dikembalikan: {{ rep.alasan }}</p>
					<img
						v-if="C.safeLocalUrl(rep.foto_url)"
						class="photo-preview"
						:src="C.safeLocalUrl(rep.foto_url)"
						:alt="'Foto hasil ' + rep.name"
					/>
					<div class="card-sunk">
						<div v-for="row in rep.hasil" :key="row.baris" class="row-between xs">
							<span>{{ row.uraian }} ({{ row.jenis }})</span>
							<span class="num">
								Lapor {{ row.qty }} · ACC {{ row.qty_diterima }} · Kembali {{ row.qty_dikembalikan }} · Sisa {{ remainingReportRow(row) }} {{ row.satuan }}
							</span>
						</div>
					</div>
					<div class="row">
						<button v-if="canAcc && rep.status === 'Menunggu'" class="btn btn-primary btn-small" type="button" @click="openAcceptSheet(rep)">
							ACC Hasil
						</button>
						<button v-if="canAcc && rep.status === 'Menunggu'" class="btn btn-danger btn-small" type="button" @click="openReturnReportSheet(rep)">
							Kembalikan
						</button>
						<button class="btn btn-small" type="button" @click="openOrder(rep.pesanan)">Lihat Kartu</button>
					</div>
				</div>
			</section>

			<!-- ==================== REKAP & DANA (MANAJER & ACCOUNTING) ==================== -->
			<section v-if="state.boot && state.tab === 'rekap'" class="stack-lg">
				<div class="page-head">
					<div>
						<h1 class="page-title">Rekap {{ cfg.hariPembayaran }} & Dana</h1>
						<p class="muted">Rekap upah, pengajuan dana ke Accounting, dan pembayaran aktual ke tukang tercatat terpisah.</p>
					</div>
				</div>

				<div v-if="cfg.jamTutupRekap" class="notice notice-info">
					Batas tutup rekap: <strong>{{ cfg.jamTutupRekap }}</strong>. Perlakuan laporan terlambat: {{ cfg.perlakuanTerlambat }}.
				</div>

				<div v-if="canManage && state.mode === 'manajer'" class="card stack-lg">
					<h2>Pratinjau Rekap {{ cfg.hariPembayaran }}</h2>
					<div class="row">
						<div class="field" style="flex: 1; min-width: 180px;">
							<label class="field-label" for="rekap-date">Tanggal {{ cfg.hariPembayaran }}</label>
							<input id="rekap-date" v-model="state.recapDate" type="date" />
						</div>
						<button class="btn" type="button" @click="refreshRecapPreview" :disabled="state.busy" style="align-self: flex-end;">
							Muat Pratinjau
						</button>
					</div>

					<template v-if="state.recapPreview">
						<div v-if="state.recapPreview.tarif_kosong && state.recapPreview.tarif_kosong.length" class="notice notice-danger" role="alert">
							<strong>{{ state.recapPreview.tarif_kosong.length }} penerimaan belum memiliki tarif (tarif kosong)</strong>
							<span>Penerimaan dengan tarif 0 tidak ikut masuk rekap. Lengkapi tarif terlebih dahulu:</span>
							<div v-for="tk in state.recapPreview.tarif_kosong" :key="tk.name" class="row-between xs">
								<span>{{ tk.name }} · {{ tk.pesanan }} ({{ tk.tukang_nama }} - {{ tk.model }})</span>
								<button class="btn btn-small" type="button" @click="openRatesForOrderName(tk.pesanan)">Atur Tarif</button>
							</div>
						</div>

						<dl class="breakdown">
							<div><dt>Tanggal rekap</dt><dd>{{ C.formatDate(state.recapPreview.tanggal) }}</dd></div>
							<div class="total"><dt>Total siap direkap</dt><dd>{{ C.formatRupiah(state.recapPreview.total) }}</dd></div>
						</dl>

						<div v-if="state.recapPreview.tukang && state.recapPreview.tukang.length" class="stack">
							<div v-for="g in state.recapPreview.tukang" :key="g.tukang" class="card-sunk">
								<div class="row-between">
									<strong>{{ g.tukang_nama }}</strong>
									<strong class="num">{{ C.formatRupiah(g.total) }}</strong>
								</div>
								<div v-for="(b, idx) in g.baris" :key="b.penerimaan + idx" class="row-between xs muted">
									<span>{{ b.pesanan }} · {{ b.uraian }} ({{ b.qty }} {{ b.satuan }} x {{ C.formatRupiah(b.tarif) }})</span>
									<span class="num">{{ C.formatRupiah(b.jumlah) }}</span>
								</div>
							</div>
						</div>
						<p v-else class="muted xs">Belum ada penerimaan bertarif yang siap direkap untuk tanggal ini.</p>

						<button
							class="btn btn-primary"
							type="button"
							:disabled="state.busy || !state.recapPreview.tukang || !state.recapPreview.tukang.length"
							@click="submitCreateRecap"
						>Buat Rekap {{ cfg.hariPembayaran }}</button>
					</template>
				</div>

				<div class="stack">
					<h2 class="section-title">Daftar Rekap</h2>
					<p v-if="!state.recaps.length && !state.loading" class="card empty">Belum ada rekap tersimpan.</p>
					<button
						v-for="r in state.recaps"
						:key="r.name"
						type="button"
						class="card card-click"
						@click="openRecapDetail(r.name)"
					>
						<div class="row-between">
							<div>
								<span class="order-code">{{ r.name }}</span>
								<h3>{{ cfg.hariPembayaran }}, {{ C.formatDate(r.tanggal) }}</h3>
							</div>
							<div class="row">
								<span class="chip" :class="'chip-' + C.rekapDanaTone(r.status_dana)">Dana: {{ r.status_dana }}</span>
								<span class="chip" :class="'chip-' + C.rekapBayarTone(r.status_bayar)">Bayar: {{ r.status_bayar }}</span>
							</div>
						</div>
						<dl class="breakdown">
							<div><dt>Total upah</dt><dd>{{ C.formatRupiah(r.total) }}</dd></div>
							<div><dt>Dana diterima / sisa dana</dt><dd>{{ C.formatRupiah(r.dana_diterima) }} / {{ C.formatRupiah(r.sisa_dana) }}</dd></div>
							<div><dt>Dibayar ke tukang / sisa bayar</dt><dd>{{ C.formatRupiah(r.dibayar) }} / {{ C.formatRupiah(r.sisa_bayar) }}</dd></div>
							<div><dt>Dana dipegang manajer</dt><dd>{{ C.formatRupiah(r.dana_dipegang) }}</dd></div>
						</dl>
					</button>
				</div>
			</section>

			<!-- ==================== TUGAS SAYA (TUKANG) ==================== -->
			<section v-if="state.boot && state.tab === 'tugas'" class="stack-lg">
				<div class="page-head">
					<div>
						<h1 class="page-title">Tugas Saya</h1>
						<p class="muted">Perbarui tahap kerja, laporkan kendala, atau kirim laporan hasil kerja.</p>
					</div>
					<label class="check">
						<input type="checkbox" v-model="state.includeDoneTasks" @change="loadTugas" />
						<span>Tampilkan selesai</span>
					</label>
				</div>

				<p v-if="!state.myTasks.length && !state.loading" class="card empty">Belum ada tugas aktif saat ini.</p>

				<div v-for="card in state.myTasks" :key="card.name" class="card stack-lg">
					<div class="row-between">
						<div>
							<span class="order-code">{{ card.name }} · {{ card.kategori }}</span>
							<h2>{{ card.model }}</h2>
						</div>
						<span class="chip" :class="'chip-' + C.cardStatusTone(card.status)">{{ card.status }}</span>
					</div>
					<p v-if="card.kain || card.warna" class="muted xs">Kain / warna: {{ [card.kain, card.warna].filter(Boolean).join(' · ') }}</p>
					<p v-if="card.spesifikasi" class="xs">Spesifikasi: {{ card.spesifikasi }}</p>
					<p class="muted xs num">Target selesai: {{ C.formatDate(card.tanggal_target) }}</p>
					<img
						v-if="C.safeLocalUrl(card.foto_url)"
						class="photo-preview"
						:src="C.safeLocalUrl(card.foto_url)"
						:alt="'Referensi ' + card.model"
					/>

					<div v-for="t in card.penugasan" :key="t.penugasan" class="card-sunk stack">
						<div class="row-between">
							<strong>Tahap: {{ t.tahap }}</strong>
							<span class="chip" :class="t.status === 'Aktif' ? 'chip-info' : 'chip-success'">{{ t.status }}</span>
						</div>

						<div v-if="t.kendala" class="notice notice-danger">
							<strong>Kendala ({{ t.kendala_jenis }}):</strong> {{ t.kendala }}
							<div class="row" style="margin-top: var(--ik-space-1);">
								<button class="btn btn-small" type="button" @click="openResolveIssueSheet(card, t)">Kendala Selesai</button>
							</div>
						</div>

						<div v-for="b in t.baris" :key="b.baris" class="row-between xs">
							<span>{{ b.uraian }} ({{ b.jenis }})</span>
							<span class="num">Total {{ b.qty }} · Lapor {{ b.qty_dilaporkan }} · ACC {{ b.qty_diterima }} · Sisa {{ b.qty_sisa }} {{ b.satuan }}</span>
						</div>

						<template v-if="t.status === 'Aktif'">
							<div class="field">
								<span class="field-label">Perbarui tahap kerja</span>
								<div class="row">
									<button
										v-for="stage in cfg.tahapOpsi.slice(1)"
										:key="stage"
										type="button"
										class="btn btn-small"
										:class="{ 'btn-stage-active': stage === t.tahap }"
										:aria-pressed="stage === t.tahap"
										:disabled="state.busy"
										@click="changeStage(card, t, stage)"
									>{{ stage }}</button>
								</div>
							</div>
							<div class="row">
								<button
									class="btn btn-primary btn-small"
									type="button"
									:disabled="state.busy || !t.baris.some((b) => b.qty_sisa > 0)"
									@click="openReportResultSheet(card, t)"
								>Lapor Hasil</button>
								<button
									v-if="!t.kendala"
									class="btn btn-danger btn-small"
									type="button"
									:disabled="state.busy"
									@click="openReportIssueSheet(card, t)"
								>Lapor Kendala</button>
							</div>
						</template>
					</div>

					<div v-if="card.laporan && card.laporan.length" class="stack">
						<span class="field-label">Riwayat laporan saya</span>
						<div v-for="rep in card.laporan" :key="rep.name" class="card-sunk xs">
							<div class="row-between">
								<strong>{{ rep.name }} · {{ C.formatDateTime(rep.dilaporkan_pada) }}</strong>
								<span class="chip" :class="'chip-' + C.reportStatusTone(rep.status)">{{ rep.status }}</span>
							</div>
							<div v-for="h in rep.hasil" :key="h.baris" class="num muted">
								{{ h.uraian }}: Lapor {{ h.qty }}, ACC {{ h.qty_diterima }}, Kembali {{ h.qty_dikembalikan }} {{ h.satuan }}
							</div>
							<p v-if="rep.alasan" class="notice notice-danger xs">Catatan pengembalian: {{ rep.alasan }}</p>
						</div>
					</div>
				</div>
			</section>

			<!-- ==================== UPAH SAYA (TUKANG) ==================== -->
			<section v-if="state.boot && state.tab === 'upah'" class="stack-lg">
				<div class="page-head">
					<div>
						<h1 class="page-title">Upah Saya</h1>
						<p class="muted">Hasil yang sudah di-ACC akan masuk rekap {{ cfg.hariPembayaran }} setelah tarif dilengkapi.</p>
					</div>
				</div>

				<template v-if="state.myEarnings">
					<div class="kpi-card kpi-card-primary">
						<span class="kpi-label">Hasil ACC Belum Direkap</span>
						<span class="kpi-val">{{ C.formatRupiah(state.myEarnings.total_belum_direkap) }}</span>
					</div>

					<div class="stack">
						<h2 class="section-title">Penerimaan Belum Direkap</h2>
						<p v-if="!state.myEarnings.belum_direkap.length" class="card empty">Tidak ada penerimaan menunggu rekap.</p>
						<div v-for="rec in state.myEarnings.belum_direkap" :key="rec.name" class="card">
							<div class="row-between">
								<div>
									<span class="order-code">{{ rec.name }} · {{ rec.pesanan }}</span>
									<h3>{{ rec.model }}</h3>
								</div>
								<span v-if="rec.tarif_kosong" class="chip chip-danger">Tarif menunggu</span>
								<strong v-else class="num">{{ C.formatRupiah(rec.total) }}</strong>
							</div>
							<div v-for="h in rec.hasil" :key="h.baris" class="row-between xs muted">
								<span>{{ h.uraian }} ({{ h.qty }} {{ h.satuan }})</span>
								<span class="num">{{ h.tarif ? C.formatRupiah(h.jumlah) : 'Tarif belum diisi' }}</span>
							</div>
						</div>
					</div>

					<div class="stack">
						<h2 class="section-title">Riwayat Slip Upah</h2>
						<p v-if="!state.myEarnings.slip.length" class="card empty">Belum ada slip upah.</p>
						<div v-for="s in state.myEarnings.slip" :key="s.name" class="card">
							<div class="row-between">
								<div>
									<span class="order-code">{{ s.name }}</span>
									<h3>{{ cfg.hariPembayaran }}, {{ C.formatDate(s.tanggal) }}</h3>
								</div>
								<span class="chip" :class="'chip-' + C.rekapBayarTone(s.status_bayar)">{{ s.status_bayar }}</span>
							</div>
							<dl class="breakdown">
								<div><dt>Total upah</dt><dd>{{ C.formatRupiah(s.total) }}</dd></div>
								<div><dt>Sudah dibayar</dt><dd>{{ C.formatRupiah(s.dibayar) }}</dd></div>
								<div class="total"><dt>Sisa belum dibayar</dt><dd>{{ C.formatRupiah(s.sisa) }}</dd></div>
							</dl>
							<div v-if="s.baris && s.baris.length" class="stack xs">
								<div v-for="(b, i) in s.baris" :key="i" class="row-between muted">
									<span>{{ b.pesanan }} · {{ b.uraian }} ({{ b.qty }} {{ b.satuan }})</span>
									<span class="num">{{ C.formatRupiah(b.jumlah) }}</span>
								</div>
							</div>
							<div v-if="s.pembayaran && s.pembayaran.length" class="stack xs">
								<span class="field-label">Riwayat pembayaran</span>
								<div v-for="p in s.pembayaran" :key="p.name" class="card-sunk row-between">
									<span>{{ C.formatDateTime(p.pada) }} · {{ p.metode }} {{ p.referensi ? '(' + p.referensi + ')' : '' }}</span>
									<strong class="num">{{ C.formatRupiah(p.jumlah) }}</strong>
								</div>
							</div>
						</div>
					</div>
				</template>
			</section>

			<!-- ==================== AKUN & PENGATURAN ==================== -->
			<section v-if="state.boot && state.tab === 'akun'" class="stack-lg">
				<h1 class="page-title">Akun & Pengaturan</h1>

				<div class="card">
					<h2>{{ state.boot.full_name }}</h2>
					<p class="muted">{{ state.boot.user }} · {{ state.boot.company }}</p>
					<div class="row">
						<span v-if="roles.manajer" class="chip chip-info">Manajer Pesanan</span>
						<span v-if="roles.penerima_hasil" class="chip chip-success">Penerima Hasil (ACC)</span>
						<span v-if="roles.tukang" class="chip chip-neutral">Tukang Borongan</span>
						<span v-if="roles.accounting" class="chip chip-info">Accounting Pesanan</span>
						<span v-if="roles.istimewa" class="chip chip-neutral">Istimewa</span>
					</div>
				</div>

				<div v-if="canManage" class="card stack-lg">
					<div class="row-between">
						<div>
							<h2>Master Tukang</h2>
							<p class="muted xs">Atur profil, keahlian Sofa/Dipan, dan kapasitas terpisah per satuan.</p>
						</div>
						<button class="btn btn-primary btn-small" type="button" @click="openTukangSheet(null)">+ Tambah Tukang</button>
					</div>
					<label class="check">
						<input type="checkbox" v-model="state.includeInactiveTukang" @change="loadAkun" />
						<span>Tampilkan tukang nonaktif</span>
					</label>
					<p v-if="!state.tukang.length" class="muted xs">Belum ada data tukang.</p>
					<div v-for="t in state.tukang" :key="t.name" class="card-sunk">
						<div class="row-between">
							<div>
								<strong>{{ t.nama }}</strong>
								<span class="muted xs"> ({{ t.user }})</span>
							</div>
							<button class="btn btn-small" type="button" @click="openTukangSheet(t)">Ubah</button>
						</div>
						<div class="row">
							<span class="chip" :class="t.aktif ? 'chip-success' : 'chip-danger'">{{ t.aktif ? 'Aktif' : 'Nonaktif' }}</span>
							<span v-if="t.bisa_sofa" class="chip chip-neutral">Sofa</span>
							<span v-if="t.bisa_dipan" class="chip chip-neutral">Dipan</span>
							<span v-for="l in C.formatLoadLines(t).lines" :key="l.satuan" class="chip chip-neutral num">{{ l.text }}</span>
						</div>
					</div>
				</div>

				<div v-if="canManage" class="card stack-lg">
					<div class="row-between">
						<div>
							<h2>Pengaturan Pesanan</h2>
							<p class="muted xs">Atur hari pembayaran, batas rekap, kewajiban foto, tahap kerja, dan metode bayar.</p>
						</div>
						<a class="btn btn-small" :href="cfg.deskSettingsUrl">Buka di Inkasakti Theme</a>
					</div>

					<div v-if="state.settingsNotice" class="notice notice-info" role="alert">{{ state.settingsNotice }}</div>

					<form class="stack" @submit.prevent="submitOperationalSettings">
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="cfg-hari">Hari pembayaran</label>
								<select id="cfg-hari" v-model="state.settingsForm.hari_pembayaran">
									<option v-for="h in ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']" :key="h" :value="h">{{ h }}</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="cfg-jam">Jam tutup rekap (WIT)</label>
								<input id="cfg-jam" v-model="state.settingsForm.jam_tutup_rekap" type="text" placeholder="Kosong = akhir hari (contoh: 16:00)" />
							</div>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="cfg-terlambat">Perlakuan laporan terlambat</label>
								<select id="cfg-terlambat" v-model="state.settingsForm.perlakuan_laporan_terlambat">
									<option value="Masuk Periode Berikutnya">Masuk Periode Berikutnya</option>
									<option value="Tetap Masuk Rekap Berjalan">Tetap Masuk Rekap Berjalan</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="cfg-dipan">Satuan default Dipan</label>
								<select id="cfg-dipan" v-model="state.settingsForm.satuan_default_dipan">
									<option v-for="s in ['Set', 'Dudukan', 'Unit']" :key="s" :value="s">{{ s }}</option>
								</select>
							</div>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="cfg-sofa-promo">Satuan default Sofa Ready Stock</label>
								<select id="cfg-sofa-promo" v-model="state.settingsForm.satuan_default_sofa_promo">
									<option v-for="s in ['Set', 'Dudukan', 'Unit']" :key="s" :value="s">{{ s }}</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="cfg-sofa-custom">Satuan default Sofa Custom</label>
								<select id="cfg-sofa-custom" v-model="state.settingsForm.satuan_default_sofa_custom">
									<option v-for="s in ['Set', 'Dudukan', 'Unit']" :key="s" :value="s">{{ s }}</option>
								</select>
							</div>
						</div>
						<div class="field">
							<label class="field-label" for="cfg-tahap">Daftar tahap kerja (pisahkan dengan koma)</label>
							<input id="cfg-tahap" v-model="state.settingsForm.daftar_tahap_kerja" type="text" />
						</div>
						<div class="field">
							<label class="field-label" for="cfg-metode">Daftar metode bayar (pisahkan dengan koma)</label>
							<input id="cfg-metode" v-model="state.settingsForm.daftar_metode_bayar" type="text" />
						</div>
						<label class="check">
							<input type="checkbox" v-model="state.settingsForm.satu_tukang_per_sofa" />
							<span>Satu tukang memegang seluruh jumlah untuk kartu Sofa</span>
						</label>
						<label class="check">
							<input type="checkbox" v-model="state.settingsForm.wajib_foto_referensi" />
							<span>Wajib lampirkan foto referensi saat buat kartu</span>
						</label>
						<label class="check">
							<input type="checkbox" v-model="state.settingsForm.wajib_foto_hasil" />
							<span>Wajib lampirkan foto hasil saat tukang melapor</span>
						</label>
						<button class="btn btn-primary" type="submit" :disabled="state.busy">Simpan Pengaturan Operasional</button>
					</form>
				</div>

				<div class="card stack">
					<h2>Tautan Cepat</h2>
					<div class="row">
						<a class="btn" href="/delivery">Inkasakti Delivery</a>
						<a class="btn" href="/app">ERP Desk</a>
						<button class="btn btn-danger" type="button" @click="doLogout" :disabled="state.busy">Keluar</button>
					</div>
				</div>
			</section>
		</main>

		<!-- ==================== BOTTOM NAV WITH PILAR ==================== -->
		<nav v-if="state.boot" class="bottom-nav" aria-label="Navigasi utama">
			<button
				v-for="t in tabs"
				:key="t.id"
				type="button"
				class="tab"
				:class="{ 'tab-active': state.tab === t.id }"
				:aria-current="state.tab === t.id ? 'page' : undefined"
				@click="selectTab(t.id)"
			>
				<span class="pilar" aria-hidden="true"></span>
				<IkIcon :name="t.icon" />
				<span>{{ t.label }}</span>
				<span v-if="t.id === 'acc' && state.pendingReportsCount > 0" class="tab-badge">
					{{ state.pendingReportsCount > 99 ? '99+' : state.pendingReportsCount }}
				</span>
			</button>
		</nav>

		<div v-if="state.toast" class="toast" role="status" aria-live="polite">{{ state.toast }}</div>

		<!-- ==================== MODAL / BOTTOM SHEETS ==================== -->
		<div v-if="state.sheet" ref="scrimRef" class="scrim" @click.self="closeSheet">
			<!-- ORDER DETAIL -->
			<div v-if="state.sheet === 'order' && state.orderDetail" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-order-title">
				<div class="sheet-head">
					<div>
						<span class="order-code">{{ state.orderDetail.name }} · {{ state.orderDetail.jenis }}</span>
						<h2 id="sheet-order-title">{{ state.orderDetail.model }}</h2>
					</div>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<div class="sheet-body">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="row">
						<span class="chip" :class="'chip-' + C.cardStatusTone(state.orderDetail.status)">{{ state.orderDetail.status }}</span>
						<span class="chip" :class="'chip-' + C.bahanStatusTone(state.orderDetail.bahan_status)">Bahan: {{ state.orderDetail.bahan_status }}</span>
						<span class="chip" :class="'chip-' + C.wageStatusTone(state.orderDetail.status_upah)">Upah: {{ state.orderDetail.status_upah }}</span>
					</div>

					<dl class="breakdown">
						<div><dt>Kategori / Jumlah</dt><dd>{{ state.orderDetail.kategori }} · {{ state.orderDetail.qty }} {{ state.orderDetail.satuan }}</dd></div>
						<div><dt>PIC</dt><dd>{{ state.orderDetail.pic_nama || state.orderDetail.pic }}</dd></div>
						<div><dt>Kain / Warna</dt><dd>{{ [state.orderDetail.kain, state.orderDetail.warna].filter(Boolean).join(' · ') || '-' }}</dd></div>
						<div><dt>Target selesai</dt><dd>{{ C.formatDate(state.orderDetail.tanggal_target) }}</dd></div>
						<div v-if="state.orderDetail.sales_order"><dt>Sales Order</dt><dd>{{ state.orderDetail.sales_order }}</dd></div>
						<div v-if="state.orderDetail.customer"><dt>Pelanggan</dt><dd>{{ state.orderDetail.customer }}</dd></div>
						<div v-if="state.orderDetail.bahan_catatan"><dt>Catatan bahan</dt><dd>{{ state.orderDetail.bahan_catatan }}</dd></div>
					</dl>

					<p v-if="state.orderDetail.spesifikasi" class="xs">Spesifikasi: {{ state.orderDetail.spesifikasi }}</p>
					<a v-if="state.orderDetail.sales_order" class="btn btn-small" href="/delivery">Buka Status Pengiriman (/delivery)</a>
					<img
						v-if="C.safeLocalUrl(state.orderDetail.foto_url)"
						class="photo-preview"
						:src="C.safeLocalUrl(state.orderDetail.foto_url)"
						:alt="'Foto ' + state.orderDetail.model"
					/>

					<div v-if="state.orderDetail.status !== 'Dibatalkan'" class="row">
						<button v-if="isOrderPic" class="btn btn-small" type="button" @click="openMaterialSheet">Cek Bahan</button>
						<button
							v-if="isOrderPic"
							class="btn btn-primary btn-small"
							type="button"
							:disabled="state.orderDetail.bahan_status !== 'Siap' || state.orderDetail.qty_belum_ditugaskan <= 0"
							@click="openAssignSheet"
						>Tugaskan Tukang</button>
						<button v-if="isOrderPic && state.orderDetail.penugasan.length" class="btn btn-small" type="button" @click="openRatesSheet()">Atur Tarif</button>
						<button v-if="canManage" class="btn btn-small" type="button" @click="openDelegateSheet">Alihkan PIC</button>
						<button
							v-if="isOrderPic && !state.orderDetail.qty_dilaporkan && !state.orderDetail.qty_diterima"
							class="btn btn-danger btn-small"
							type="button"
							@click="openCancelOrderSheet"
						>Batalkan Kartu</button>
					</div>
					<p v-if="isOrderPic && state.orderDetail.bahan_status !== 'Siap' && state.orderDetail.status !== 'Dibatalkan'" class="notice notice-info xs">
						Tandai status bahan menjadi Siap terlebih dahulu sebelum menugaskan tukang.
					</p>

					<div class="stack">
						<h3>Penugasan</h3>
						<p v-if="!state.orderDetail.penugasan.length" class="muted xs">Belum ada tukang ditugaskan.</p>
						<div v-for="t in state.orderDetail.penugasan" :key="t.penugasan" class="card-sunk">
							<div class="row-between">
								<strong>{{ t.tukang_nama }} · {{ t.tahap }}</strong>
								<span class="chip" :class="t.status === 'Aktif' ? 'chip-info' : (t.status === 'Selesai' ? 'chip-success' : 'chip-danger')">{{ t.status }}</span>
							</div>
							<div v-if="t.kendala" class="notice notice-danger xs">
								<strong>Kendala ({{ t.kendala_jenis }}):</strong> {{ t.kendala }}
								<div class="row"><button class="btn btn-small" type="button" @click="openResolveIssueSheet(state.orderDetail, t)">Selesaikan Kendala</button></div>
							</div>
							<div v-for="b in t.baris" :key="b.baris" class="row-between xs">
								<span>{{ b.uraian }} ({{ b.jenis }})</span>
								<span class="num">{{ b.qty_diterima }}/{{ b.qty }} {{ b.satuan }} · {{ b.tarif ? C.formatRupiah(b.tarif) : 'Tarif kosong' }}</span>
							</div>
							<div v-if="isOrderPic && t.status === 'Aktif'" class="row">
								<button class="btn btn-danger btn-small" type="button" @click="openWithdrawSheet(t)">Tarik Tugas</button>
							</div>
						</div>
					</div>

					<div v-if="state.orderDetail.penerimaan && state.orderDetail.penerimaan.length" class="stack">
						<h3>Penerimaan Hasil</h3>
						<div v-for="rec in state.orderDetail.penerimaan" :key="rec.name" class="card-sunk xs">
							<div class="row-between">
								<strong>{{ rec.name }} · {{ rec.tukang_nama }}</strong>
								<span class="chip" :class="'chip-' + C.receiptStatusTone(rec.status)">{{ rec.status }}</span>
							</div>
							<div class="row-between muted num">
								<span>{{ C.formatDateTime(rec.diterima_pada) }}</span>
								<span>{{ rec.tarif_kosong ? 'Tarif kosong' : C.formatRupiah(rec.total) }}</span>
							</div>
							<div v-if="canAcc && rec.status === 'Diterima'" class="row">
								<button class="btn btn-danger btn-small" type="button" @click="openCancelReceiptSheet(rec)">Batalkan Penerimaan</button>
							</div>
						</div>
					</div>

					<div v-if="state.orderDetail.riwayat && state.orderDetail.riwayat.length" class="stack">
						<h3>Riwayat Audit</h3>
						<ul class="audit-list">
							<li v-for="(log, idx) in state.orderDetail.riwayat" :key="idx" class="audit-item">
								<strong>{{ log.aksi }}</strong> · {{ log.oleh }} · {{ C.formatDateTime(log.pada) }}
								<div class="muted">{{ log.detail }}</div>
							</li>
						</ul>
					</div>
				</div>
			</div>

			<!-- CREATE ORDER -->
			<div v-else-if="state.sheet === 'create'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-create-title">
				<div class="sheet-head">
					<h2 id="sheet-create-title">Buat Kartu Produksi</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitCreateOrder">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="segmented" role="group" aria-label="Jenis kartu">
						<button type="button" :class="{ on: state.createForm.jenis === 'Custom' }" @click="onCreateJenisChange('Custom')">Custom (SO)</button>
						<button type="button" :class="{ on: state.createForm.jenis === 'Ready Stock' }" @click="onCreateJenisChange('Ready Stock')">Ready Stock</button>
					</div>

					<template v-if="state.createForm.jenis === 'Custom'">
						<div v-if="state.customLinesError" class="notice notice-info xs">{{ state.customLinesError }}</div>
						<div class="field">
							<label class="field-label" for="co-search">Pilih baris Sales Order</label>
							<input id="co-search" v-model="state.createForm.customSearch" type="search" placeholder="Cari SO, pelanggan, model, kain..." />
						</div>
						<div class="stack" style="max-height: 220px; overflow-y: auto;">
							<button
								v-for="line in filteredCustomLines"
								:key="line.sales_order + ':' + line.sales_order_item"
								type="button"
								class="source-item"
								:class="{ selected: state.createForm.sales_order_item === line.sales_order_item }"
								@click="pickCustomLine(line)"
							>
								<div class="row-between">
									<strong>{{ line.sales_order }} · {{ line.model }}</strong>
									<span class="chip chip-neutral">{{ line.category }}</span>
								</div>
								<span class="muted xs">{{ line.customer }} · {{ line.qty }} {{ line.satuan || C.defaultSatuanFor({ jenis: 'Custom', kategori: line.category }, cfg) }} · Target {{ C.formatDate(line.due_date) }}</span>
								<span v-if="line.fabric || line.color" class="muted xs">
									Bahan: {{ [line.fabric, line.color].filter(Boolean).join(' · ') }}
									<template v-if="line.fabric_stock != null"> (Stok: {{ line.fabric_stock }} {{ line.fabric_uom }})</template>
								</span>
								<span v-if="line.dp_total != null || line.customer_balance != null" class="muted xs num">
									<template v-if="line.dp_total != null">DP: {{ C.formatRupiah(line.dp_total) }}</template>
									<template v-if="line.customer_balance != null"> · Sisa tagihan: {{ C.formatRupiah(line.customer_balance) }}</template>
								</span>
							</button>
							<p v-if="!filteredCustomLines.length" class="muted xs">Tidak ada baris pesanan custom yang menunggu kartu.</p>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="co-satuan">Satuan</label>
								<select id="co-satuan" v-model="state.createForm.satuan">
									<option v-for="s in C.SATUAN_ORDER" :key="s" :value="s">{{ s }}</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="co-qty">Jumlah</label>
								<input
									id="co-qty"
									v-model.number="state.createForm.qty"
									type="number"
									min="1"
									step="1"
									:readonly="state.createForm.satuan !== 'Dudukan' && state.createForm.sourceQty != null"
								/>
							</div>
						</div>
					</template>

					<template v-else>
						<div v-if="state.readyModels.length" class="field">
							<label class="field-label" for="rs-preset">Ambil dari daftar model (opsional)</label>
							<select id="rs-preset" @change="pickReadyModel($event.target.value)">
								<option value="">-- Pilih model ready stock --</option>
								<option v-for="m in state.readyModels" :key="m.item_code" :value="m.item_code">{{ m.model }} ({{ m.kategori }})</option>
							</select>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="rs-kat">Kategori</label>
								<select id="rs-kat" v-model="state.createForm.kategori" @change="onReadyKategoriChange">
									<option value="Sofa">Sofa</option>
									<option value="Dipan">Dipan</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="rs-model">Model</label>
								<input id="rs-model" v-model="state.createForm.model" type="text" required />
							</div>
						</div>
						<div v-if="state.materials.length" class="field">
							<label class="field-label" for="rs-mat">Pilih kain / bahan (stok gudang)</label>
							<select id="rs-mat" @change="pickMaterial($event.target.value)">
								<option value="">-- Pilih bahan --</option>
								<option v-for="mat in state.materials" :key="mat.item_code" :value="mat.item_code">
									{{ mat.label }}{{ mat.stock_qty != null ? ' (Stok: ' + mat.stock_qty + ' ' + mat.uom + ')' : '' }}
								</option>
							</select>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="rs-kain">Kain</label>
								<input id="rs-kain" v-model="state.createForm.kain" type="text" />
							</div>
							<div class="field">
								<label class="field-label" for="rs-warna">Warna</label>
								<input id="rs-warna" v-model="state.createForm.warna" type="text" />
							</div>
						</div>
						<div class="grid-2">
							<div class="field">
								<label class="field-label" for="rs-satuan">Satuan</label>
								<select id="rs-satuan" v-model="state.createForm.satuan">
									<option v-for="s in C.SATUAN_ORDER" :key="s" :value="s">{{ s }}</option>
								</select>
							</div>
							<div class="field">
								<label class="field-label" for="rs-qty">Jumlah</label>
								<input id="rs-qty" v-model.number="state.createForm.qty" type="number" min="1" step="1" required />
							</div>
						</div>
						<div class="field">
							<label class="field-label" for="rs-target">Target selesai</label>
							<input id="rs-target" v-model="state.createForm.tanggal_target" type="date" />
						</div>
						<div class="field">
							<label class="field-label" for="rs-spec">Spesifikasi</label>
							<textarea id="rs-spec" v-model="state.createForm.spesifikasi"></textarea>
						</div>
					</template>

					<div class="field">
						<label class="field-label" for="co-pic">PIC Manajer {{ requirePicSelect ? '(Wajib)' : '(Opsional)' }}</label>
						<select id="co-pic" v-model="state.createForm.pic" :required="requirePicSelect">
							<option v-if="!requirePicSelect" value="">Saya sendiri</option>
							<option v-for="m in state.manajer" :key="m.user" :value="m.user">{{ m.full_name }}</option>
						</select>
					</div>

					<div class="field photo-picker">
						<label class="field-label" for="co-photo">Foto referensi ({{ cfg.wajibFotoReferensi ? 'Wajib' : 'Opsional' }})</label>
						<input id="co-photo" type="file" accept="image/jpeg,image/png" @change="onPickPhoto($event, state.createForm)" />
						<img v-if="state.createForm.foto_data_url" class="photo-preview" :src="state.createForm.foto_data_url" alt="Pratinjau foto referensi" />
						<button v-if="state.createForm.foto_data_url" class="btn btn-small" type="button" @click="state.createForm.foto_data_url = ''">Hapus Foto</button>
					</div>

					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">
						{{ state.busy ? 'Menyimpan...' : 'Simpan Kartu' }}
					</button>
				</form>
			</div>

			<!-- SET MATERIAL -->
			<div v-else-if="state.sheet === 'material'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-mat-title">
				<div class="sheet-head">
					<h2 id="sheet-mat-title">Cek Bahan · {{ state.orderDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitMaterial">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="mat-status">Status bahan</label>
						<select id="mat-status" v-model="state.materialForm.bahan_status">
							<option v-for="st in (state.boot?.pilihan?.bahan_status || ['Belum Dicek', 'Siap', 'Kurang'])" :key="st" :value="st">{{ st }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="mat-note">Catatan bahan</label>
						<textarea id="mat-note" v-model="state.materialForm.catatan" placeholder="Catatan stok kain, rangka, atau busa..."></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Simpan Status Bahan</button>
				</form>
			</div>

			<!-- ASSIGN ORDER -->
			<div v-else-if="state.sheet === 'assign'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-assign-title">
				<div class="sheet-head">
					<h2 id="sheet-assign-title">Tugaskan Tukang · {{ state.orderDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitAssign(false)">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div v-if="state.assignForm.overflowWarning" class="notice notice-danger" role="alert">
						<strong>Kapasitas Tukang Terlampaui</strong>
						<span>{{ state.assignForm.overflowWarning }}</span>
						<div class="row" style="margin-top: var(--ik-space-2);">
							<button class="btn btn-primary btn-small" type="button" :disabled="state.busy" @click="submitAssign(true)">
								Tetap Tugaskan (Lewati Kapasitas)
							</button>
							<button class="btn btn-small" type="button" @click="state.assignForm.overflowWarning = ''">Pilih Tukang Lain</button>
						</div>
					</div>
					<p v-if="state.orderDetail.kategori === 'Sofa' && cfg.satuTukangPerSofa" class="notice notice-info xs">
						Sofa dipegang satu tukang untuk seluruh jumlah ({{ state.orderDetail.qty }} {{ state.orderDetail.satuan }}).
					</p>
					<div class="field">
						<label class="field-label" for="as-tukang">Pilih tukang ({{ state.orderDetail.kategori }})</label>
						<select id="as-tukang" v-model="state.assignForm.tukang" required>
							<option v-for="t in eligibleTukangForOrder" :key="t.name" :value="t.name">
								{{ t.nama }} — {{ C.formatLoadLines(t).lines.map((l) => l.text).join(', ') || 'Kosong' }}
							</option>
						</select>
					</div>
					<div class="grid-2">
						<div class="field">
							<label class="field-label" for="as-qty">Jumlah ({{ state.orderDetail.satuan }})</label>
							<input
								id="as-qty"
								v-model.number="state.assignForm.qty"
								type="number"
								min="1"
								:max="state.orderDetail.qty_belum_ditugaskan"
								step="1"
								:readonly="state.orderDetail.kategori === 'Sofa' && cfg.satuTukangPerSofa"
								required
							/>
						</div>
						<div class="field">
							<label class="field-label" for="as-tarif">Tarif pokok (Rp, 0 = isi nanti)</label>
							<input id="as-tarif" v-model.number="state.assignForm.tarif" type="number" min="0" step="1000" />
						</div>
					</div>

					<div class="stack">
						<div class="row-between">
							<span class="field-label">Baris ekstra (meja, bantal, dll.)</span>
							<button class="btn btn-small" type="button" @click="addEkstraRow">+ Tambah Ekstra</button>
						</div>
						<div v-for="(ek, idx) in state.assignForm.ekstra" :key="idx" class="card-sunk stack">
							<div class="row-between">
								<strong class="xs">Ekstra #{{ idx + 1 }}</strong>
								<button class="btn btn-danger btn-small" type="button" @click="removeEkstraRow(idx)">Hapus</button>
							</div>
							<input v-model="ek.uraian" type="text" placeholder="Uraian ekstra (mis. Bantal sofa)" :aria-label="'Uraian ekstra ' + (idx + 1)" />
							<div class="grid-2">
								<select v-model="ek.satuan" :aria-label="'Satuan ekstra ' + (idx + 1)">
									<option v-for="s in C.SATUAN_ORDER" :key="s" :value="s">{{ s }}</option>
								</select>
								<input v-model.number="ek.qty" type="number" min="1" step="1" placeholder="Qty" :aria-label="'Jumlah ekstra ' + (idx + 1)" />
							</div>
							<input v-model.number="ek.tarif" type="number" min="0" step="1000" placeholder="Tarif (Rp)" :aria-label="'Tarif ekstra ' + (idx + 1)" />
						</div>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy || !eligibleTukangForOrder.length">Tugaskan</button>
				</form>
			</div>

			<!-- WITHDRAW ASSIGNMENT -->
			<div v-else-if="state.sheet === 'withdraw'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-wd-title">
				<div class="sheet-head">
					<h2 id="sheet-wd-title">Tarik Tugas · {{ state.activeAssignment?.tukang_nama }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitWithdraw">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="notice notice-info xs">
						Sofa hanya dapat ditarik sebelum mulai dikerjakan. Dipan dapat ditarik untuk melepas sisa yang belum diterima.
					</p>
					<div class="field">
						<label class="field-label" for="wd-reason">Alasan penarikan tugas</label>
						<textarea id="wd-reason" v-model="state.withdrawForm.alasan" required></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Tarik Tugas</button>
				</form>
			</div>

			<!-- SET RATES -->
			<div v-else-if="state.sheet === 'rates'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-rates-title">
				<div class="sheet-head">
					<h2 id="sheet-rates-title">Atur Tarif · {{ state.orderDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitRates">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="notice notice-info xs">Tarif baru melengkapi penerimaan yang masih bertarif kosong (0); penerimaan yang sudah bertarif menyimpan tarif saat diterima.</p>
					<div v-for="r in state.ratesForm.rows" :key="r.baris" class="card-sunk">
						<div class="row-between xs">
							<strong>{{ r.uraian }} ({{ r.jenis }})</strong>
							<span v-if="!r.tarif" class="chip chip-danger">Tarif kosong</span>
						</div>
						<span class="muted xs">{{ r.tukang_nama }} · {{ r.qty }} {{ r.satuan }}</span>
						<div class="field">
							<label class="field-label" :for="'rate-' + r.baris">Tarif per {{ r.satuan }} (Rp)</label>
							<input :id="'rate-' + r.baris" v-model.number="r.tarif" type="number" min="0" step="1000" />
						</div>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Simpan Tarif</button>
				</form>
			</div>

			<!-- DELEGATE PIC -->
			<div v-else-if="state.sheet === 'delegate'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-del-title">
				<div class="sheet-head">
					<h2 id="sheet-del-title">Alihkan PIC · {{ state.orderDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitDelegate">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="del-pic">PIC Manajer baru</label>
						<select id="del-pic" v-model="state.delegateForm.pic" required>
							<option v-for="m in state.manajer" :key="m.user" :value="m.user">{{ m.full_name }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="del-alasan">Alasan (opsional)</label>
						<textarea id="del-alasan" v-model="state.delegateForm.alasan"></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Alihkan PIC</button>
				</form>
			</div>

			<!-- CANCEL ORDER -->
			<div v-else-if="state.sheet === 'cancelOrder'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-co-title">
				<div class="sheet-head">
					<h2 id="sheet-co-title">Batalkan Kartu · {{ state.orderDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitCancelOrder">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="cancel-order-alasan">Alasan pembatalan</label>
						<textarea id="cancel-order-alasan" v-model="state.cancelOrderForm.alasan" required></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Konfirmasi Batalkan Kartu</button>
				</form>
			</div>

			<!-- ACCEPT REPORT -->
			<div v-else-if="state.sheet === 'accept' && state.activeReport" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-acc-title">
				<div class="sheet-head">
					<h2 id="sheet-acc-title">ACC Hasil · {{ state.activeReport.name }}</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitAccept(false)">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="muted xs">Anda dapat menerima seluruh sisa atau sebagian jumlah per baris.</p>
					<div v-for="row in state.activeReport.hasil" :key="row.baris" class="card-sunk">
						<div class="row-between xs">
							<strong>{{ row.uraian }}</strong>
							<span class="muted num">Sisa laporan: {{ remainingReportRow(row) }} {{ row.satuan }}</span>
						</div>
						<div class="field">
							<label class="field-label" :for="'acc-' + row.baris">Jumlah diterima</label>
							<input
								:id="'acc-' + row.baris"
								v-model.number="state.acceptForm.qtyMap[row.baris]"
								type="number"
								min="0"
								:max="remainingReportRow(row)"
								step="1"
							/>
						</div>
					</div>
					<div class="field">
						<label class="field-label" for="acc-note">Catatan ACC (opsional)</label>
						<textarea id="acc-note" v-model="state.acceptForm.catatan"></textarea>
					</div>
					<div class="row">
						<button class="btn btn-primary" style="flex: 1;" type="submit" :disabled="state.busy">Simpan Jumlah ACC</button>
						<button class="btn" type="button" :disabled="state.busy" @click="submitAccept(true)">Terima Semua Sisa</button>
					</div>
				</form>
			</div>

			<!-- RETURN REPORT -->
			<div v-else-if="state.sheet === 'returnReport' && state.activeReport" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-ret-title">
				<div class="sheet-head">
					<h2 id="sheet-ret-title">Kembalikan Laporan · {{ state.activeReport.name }}</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitReturnReport">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="ret-alasan">Alasan pengembalian (wajib)</label>
						<textarea id="ret-alasan" v-model="state.returnForm.alasan" required placeholder="Jelaskan perbaikan yang diperlukan tukang..."></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Kembalikan ke Tukang</button>
				</form>
			</div>

			<!-- CANCEL RECEIPT -->
			<div v-else-if="state.sheet === 'cancelReceipt' && state.activeReceipt" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-cr-title">
				<div class="sheet-head">
					<h2 id="sheet-cr-title">Batalkan Penerimaan · {{ state.activeReceipt.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'order'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitCancelReceipt">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="notice notice-info xs">Hanya penerimaan yang belum masuk rekap yang dapat dibatalkan. Jumlah akan kembali menunggu ACC.</p>
					<div class="field">
						<label class="field-label" for="cr-alasan">Alasan pembatalan</label>
						<textarea id="cr-alasan" v-model="state.cancelReceiptForm.alasan" required></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Batalkan Penerimaan</button>
				</form>
			</div>

			<!-- RECAP DETAIL -->
			<div v-else-if="state.sheet === 'recapDetail' && state.recapDetail" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-rekap-title">
				<div class="sheet-head">
					<div>
						<span class="order-code">{{ state.recapDetail.name }}</span>
						<h2 id="sheet-rekap-title">Rekap {{ cfg.hariPembayaran }}, {{ C.formatDate(state.recapDetail.tanggal) }}</h2>
					</div>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<div class="sheet-body">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="row">
						<span class="chip" :class="'chip-' + C.rekapDanaTone(state.recapDetail.status_dana)">Dana: {{ state.recapDetail.status_dana }}</span>
						<span class="chip" :class="'chip-' + C.rekapBayarTone(state.recapDetail.status_bayar)">Bayar: {{ state.recapDetail.status_bayar }}</span>
					</div>

					<dl class="breakdown">
						<div><dt>Total upah</dt><dd>{{ C.formatRupiah(state.recapDetail.total) }}</dd></div>
						<div><dt>Dana diterima dari Accounting</dt><dd>{{ C.formatRupiah(state.recapDetail.dana_diterima) }}</dd></div>
						<div><dt>Sisa dana (Accounting)</dt><dd>{{ C.formatRupiah(state.recapDetail.sisa_dana) }}</dd></div>
						<div><dt>Sudah dibayar ke tukang</dt><dd>{{ C.formatRupiah(state.recapDetail.dibayar) }}</dd></div>
						<div><dt>Dana dipegang manajer</dt><dd>{{ C.formatRupiah(state.recapDetail.dana_dipegang) }}</dd></div>
						<div class="total"><dt>Sisa bayar ke tukang</dt><dd>{{ C.formatRupiah(state.recapDetail.sisa_bayar) }}</dd></div>
					</dl>

					<div v-if="canManage && state.recapDetail.status_dana === 'Draf'" class="notice notice-info xs">
						Mengajukan dana ke Accounting belum berarti upah sudah dibayarkan ke tukang.
					</div>

					<div class="row">
						<button
							v-if="canManage && state.recapDetail.status_dana === 'Draf'"
							class="btn btn-primary btn-small"
							type="button"
							:disabled="state.busy"
							@click="submitRequestFunds"
						>Ajukan Dana ke Accounting</button>
						<button
							v-if="canAccounting && (state.recapDetail.status_dana === 'Diajukan' || state.recapDetail.status_dana === 'Diterima Sebagian')"
							class="btn btn-primary btn-small"
							type="button"
							@click="openRecordFundsSheet"
						>Catat Penyerahan Dana</button>
						<button
							v-if="canManage && (state.recapDetail.status_dana === 'Draf' || state.recapDetail.status_dana === 'Diajukan') && !state.recapDetail.dana_diterima"
							class="btn btn-danger btn-small"
							type="button"
							@click="openCancelRecapSheet"
						>Batalkan Rekap</button>
					</div>

					<div v-if="state.recapDetail.dana && state.recapDetail.dana.length" class="stack">
						<h3>Riwayat Penyerahan Dana</h3>
						<div v-for="d in state.recapDetail.dana" :key="d.name" class="card-sunk xs">
							<div class="row-between">
								<strong>{{ C.formatRupiah(d.jumlah) }}</strong>
								<span class="muted">{{ C.formatDateTime(d.pada) }}</span>
							</div>
							<span class="muted">Oleh {{ d.oleh }} ke {{ d.penerima }} · {{ d.metode || '-' }} {{ d.referensi ? '· Ref: ' + d.referensi : '' }}</span>
						</div>
					</div>

					<div class="stack">
						<h3>Slip Upah per Tukang</h3>
						<div v-for="s in state.recapDetail.slip" :key="s.name" class="card-sunk stack">
							<div class="row-between">
								<div>
									<strong>{{ s.tukang_nama }}</strong>
									<span class="muted xs"> · {{ s.name }}</span>
								</div>
								<span class="chip" :class="'chip-' + C.rekapBayarTone(s.status_bayar)">{{ s.status_bayar }}</span>
							</div>
							<div class="row-between xs num">
								<span>Total {{ C.formatRupiah(s.total) }} · Dibayar {{ C.formatRupiah(s.dibayar) }}</span>
								<strong>Sisa {{ C.formatRupiah(s.sisa) }}</strong>
							</div>
							<div v-for="(b, i) in s.baris" :key="i" class="row-between xs muted">
								<span>{{ b.pesanan }} · {{ b.uraian }} ({{ b.qty }} {{ b.satuan }})</span>
								<span class="num">{{ C.formatRupiah(b.jumlah) }}</span>
							</div>
							<div v-if="s.pembayaran && s.pembayaran.length" class="stack xs">
								<div v-for="p in s.pembayaran" :key="p.name" class="row-between muted">
									<span>Dibayar {{ C.formatDateTime(p.pada) }} ({{ p.metode }}{{ p.referensi ? ', ' + p.referensi : '' }})</span>
									<span class="num">{{ C.formatRupiah(p.jumlah) }}</span>
								</div>
							</div>
							<div v-if="canManage && s.sisa > 0 && state.recapDetail.status_dana !== 'Dibatalkan'" class="row">
								<button
									class="btn btn-primary btn-small"
									type="button"
									:disabled="state.recapDetail.dana_dipegang <= 0"
									@click="openPayTukangSheet(s)"
								>Bayar Tukang</button>
								<span v-if="state.recapDetail.dana_dipegang <= 0" class="muted xs">Menunggu dana dari Accounting</span>
							</div>
						</div>
					</div>
				</div>
			</div>

			<!-- CANCEL RECAP -->
			<div v-else-if="state.sheet === 'cancelRecap'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-crekap-title">
				<div class="sheet-head">
					<h2 id="sheet-crekap-title">Batalkan Rekap · {{ state.recapDetail.name }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'recapDetail'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitCancelRecap">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="crekap-alasan">Alasan pembatalan</label>
						<textarea id="crekap-alasan" v-model="state.cancelRecapForm.alasan" required></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Konfirmasi Batalkan Rekap</button>
				</form>
			</div>

			<!-- RECORD FUNDS (ACCOUNTING) -->
			<div v-else-if="state.sheet === 'recordFunds'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-funds-title">
				<div class="sheet-head">
					<h2 id="sheet-funds-title">Catat Penyerahan Dana</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'recapDetail'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitRecordFunds">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="muted xs">Sisa dana diajukan: <strong class="num">{{ C.formatRupiah(state.recapDetail.sisa_dana) }}</strong>. Penyerahan boleh bertahap.</p>
					<div class="field">
						<label class="field-label" for="rf-jumlah">Jumlah dana diserahkan (Rp)</label>
						<input id="rf-jumlah" v-model.number="state.recordFundsForm.jumlah" type="number" min="1" :max="state.recapDetail.sisa_dana" required />
					</div>
					<div class="field">
						<label class="field-label" for="rf-penerima">Penerima dana (opsional)</label>
						<select id="rf-penerima" v-model="state.recordFundsForm.penerima">
							<option value="">Default (pengaju rekap)</option>
							<option v-for="m in state.manajer" :key="m.user" :value="m.user">{{ m.full_name }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="rf-metode">Metode</label>
						<select id="rf-metode" v-model="state.recordFundsForm.metode">
							<option v-for="m in cfg.metodeBayarOpsi" :key="m" :value="m">{{ m }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="rf-ref">Nomor bukti / referensi akuntansi</label>
						<input id="rf-ref" v-model="state.recordFundsForm.referensi" type="text" placeholder="Contoh: BKK-2026-001" />
					</div>
					<div class="field">
						<label class="field-label" for="rf-catatan">Catatan</label>
						<textarea id="rf-catatan" v-model="state.recordFundsForm.catatan"></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Simpan Penyerahan Dana</button>
				</form>
			</div>

			<!-- PAY TUKANG -->
			<div v-else-if="state.sheet === 'payTukang' && state.activeSlip" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-pay-title">
				<div class="sheet-head">
					<h2 id="sheet-pay-title">Bayar Tukang · {{ state.activeSlip.tukang_nama }}</h2>
					<button class="btn btn-icon" type="button" @click="state.sheet = 'recapDetail'" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitPayTukang">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<dl class="breakdown">
						<div><dt>Sisa upah slip</dt><dd>{{ C.formatRupiah(state.activeSlip.sisa) }}</dd></div>
						<div><dt>Dana dipegang manajer</dt><dd>{{ C.formatRupiah(state.recapDetail.dana_dipegang) }}</dd></div>
					</dl>
					<div class="field">
						<label class="field-label" for="pt-jumlah">Jumlah dibayar (Rp)</label>
						<input id="pt-jumlah" v-model.number="state.payTukangForm.jumlah" type="number" min="1" required />
					</div>
					<div class="field">
						<label class="field-label" for="pt-metode">Metode pembayaran</label>
						<select id="pt-metode" v-model="state.payTukangForm.metode" required>
							<option v-for="m in cfg.metodeBayarOpsi" :key="m" :value="m">{{ m }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="pt-penerima">Penerima</label>
						<input id="pt-penerima" v-model="state.payTukangForm.penerima" type="text" required />
					</div>
					<div class="field">
						<label class="field-label" for="pt-ref">Referensi (opsional)</label>
						<input id="pt-ref" v-model="state.payTukangForm.referensi" type="text" />
					</div>
					<div class="field">
						<label class="field-label" for="pt-catatan">Catatan (opsional)</label>
						<textarea id="pt-catatan" v-model="state.payTukangForm.catatan"></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Catat Pembayaran</button>
				</form>
			</div>

			<!-- REPORT ISSUE (TUKANG) -->
			<div v-else-if="state.sheet === 'reportIssue'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-issue-title">
				<div class="sheet-head">
					<h2 id="sheet-issue-title">Lapor Kendala</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitReportIssue">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="is-jenis">Jenis kendala</label>
						<select id="is-jenis" v-model="state.issueForm.kendala_jenis">
							<option v-for="j in (state.boot?.pilihan?.kendala_jenis || ['Bahan', 'Alat', 'Spesifikasi', 'Lainnya'])" :key="j" :value="j">{{ j }}</option>
						</select>
					</div>
					<div class="field">
						<label class="field-label" for="is-desc">Keterangan kendala</label>
						<textarea id="is-desc" v-model="state.issueForm.kendala" required></textarea>
					</div>
					<button class="btn btn-danger btn-full" type="submit" :disabled="state.busy">Kirim Laporan Kendala</button>
				</form>
			</div>

			<!-- RESOLVE ISSUE -->
			<div v-else-if="state.sheet === 'resolveIssue'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-res-title">
				<div class="sheet-head">
					<h2 id="sheet-res-title">Tandai Kendala Selesai</h2>
					<button class="btn btn-icon" type="button" @click="state.mode === 'tukang' ? closeSheet() : (state.sheet = 'order')" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitResolveIssue">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="res-note">Catatan penyelesaian (opsional)</label>
						<textarea id="res-note" v-model="state.resolveForm.catatan"></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Simpan</button>
				</form>
			</div>

			<!-- REPORT RESULT (TUKANG) -->
			<div v-else-if="state.sheet === 'reportResult' && state.activeAssignment" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-rr-title">
				<div class="sheet-head">
					<h2 id="sheet-rr-title">Lapor Hasil Kerja</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitReportResult">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<p class="notice notice-info xs">Laporan hasil akan diperiksa penerima hasil (ACC) terlebih dahulu sebelum masuk rekap upah {{ cfg.hariPembayaran }}.</p>
					<div v-for="b in state.activeAssignment.baris" :key="b.baris" class="card-sunk">
						<div class="row-between xs">
							<strong>{{ b.uraian }} ({{ b.jenis }})</strong>
							<span class="muted num">Sisa dapat dilapor: {{ b.qty_sisa }} {{ b.satuan }}</span>
						</div>
						<div class="field">
							<label class="field-label" :for="'rr-' + b.baris">Jumlah selesai</label>
							<input :id="'rr-' + b.baris" v-model.number="state.reportResultForm.qtyMap[b.baris]" type="number" min="0" :max="b.qty_sisa" step="1" />
						</div>
					</div>
					<div class="field">
						<label class="field-label" for="rr-note">Catatan (opsional)</label>
						<textarea id="rr-note" v-model="state.reportResultForm.catatan"></textarea>
					</div>
					<div class="field photo-picker">
						<label class="field-label" for="rr-photo">Foto hasil ({{ cfg.wajibFotoHasil ? 'Wajib' : 'Opsional' }})</label>
						<input id="rr-photo" type="file" accept="image/jpeg,image/png" @change="onPickPhoto($event, state.reportResultForm)" />
						<img v-if="state.reportResultForm.foto_data_url" class="photo-preview" :src="state.reportResultForm.foto_data_url" alt="Pratinjau foto hasil" />
						<button v-if="state.reportResultForm.foto_data_url" class="btn btn-small" type="button" @click="state.reportResultForm.foto_data_url = ''">Hapus Foto</button>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Kirim Laporan Hasil</button>
				</form>
			</div>

			<!-- EDIT TUKANG MASTER -->
			<div v-else-if="state.sheet === 'editTukang'" class="sheet" role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="sheet-tk-title">
				<div class="sheet-head">
					<h2 id="sheet-tk-title">{{ state.tukangForm.name ? 'Ubah Profil Tukang' : 'Tambah Tukang' }}</h2>
					<button class="btn btn-icon" type="button" @click="closeSheet" aria-label="Tutup dialog"><IkIcon name="x" /></button>
				</div>
				<form class="sheet-body" @submit.prevent="submitSaveTukang">
					<div v-if="state.sheetError" class="notice notice-danger" role="alert">{{ state.sheetError }}</div>
					<div class="field">
						<label class="field-label" for="tk-nama">Nama tukang</label>
						<input id="tk-nama" v-model="state.tukangForm.nama" type="text" required />
					</div>
					<div class="field">
						<label class="field-label" for="tk-user">Akun pengguna ERP (role Tukang Borongan)</label>
						<input id="tk-user" v-model="state.tukangForm.user" type="text" required placeholder="tukang@inkasakti.co.id" />
					</div>
					<div class="row">
						<label class="check"><input type="checkbox" v-model="state.tukangForm.aktif" /><span>Aktif</span></label>
						<label class="check"><input type="checkbox" v-model="state.tukangForm.bisa_sofa" /><span>Bisa Sofa</span></label>
						<label class="check"><input type="checkbox" v-model="state.tukangForm.bisa_dipan" /><span>Bisa Dipan</span></label>
					</div>
					<div class="stack">
						<span class="field-label">Kapasitas maksimal per satuan (kosongkan bila tidak dibatasi)</span>
						<div class="grid-2">
							<div v-for="sat in C.SATUAN_ORDER" :key="sat" class="field">
								<label class="field-label" :for="'tk-kap-' + sat">{{ sat }}</label>
								<input :id="'tk-kap-' + sat" v-model="state.tukangForm.kapasitas[sat]" type="number" min="1" step="1" placeholder="Tidak dibatasi" />
							</div>
						</div>
					</div>
					<div class="field">
						<label class="field-label" for="tk-catatan">Catatan</label>
						<textarea id="tk-catatan" v-model="state.tukangForm.catatan"></textarea>
					</div>
					<button class="btn btn-primary btn-full" type="submit" :disabled="state.busy">Simpan Profil Tukang</button>
				</form>
			</div>
		</div>
	</div>
	`,
};

createApp(App).mount("#app");
