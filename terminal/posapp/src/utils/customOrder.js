// Util halaman Custom (murni, tanpa React/zustand). Harga TIDAK dihitung di sini: selalu dari server (api.quote).

// "221 211" -> [[2,2,1],[2,1,1]]; kosong -> []; selain digit 1-9 dan spasi -> Error.
export const parseSets = (text) => {
  const value = String(text ?? "").trim();
  if (!value) return [];
  if (!/^[1-9\s]+$/.test(value)) throw new Error("Set hanya boleh berisi angka 1-9 dan spasi.");
  return value.split(/\s+/).map((set) => [...set].map(Number));
};

// Tab Kain/Kulit; tab nonaktif bila tak ada bahan tersedia, bahan di luar `tersedia` nonaktif.
export const bahanTabs = (bahan, tersedia) =>
  ["Kain", "Kulit"].map((grup) => {
    const items = bahan
      .filter((b) => b.grup === grup)
      .map((b) => ({ ...b, disabled: !tersedia.includes(b.item_code) }));
    return { grup, disabled: items.every((i) => i.disabled), items };
  });

// Baris keranjang dari hasil quote server; rate = unit_total server.
export const cartLineFromQuote = (quote, qty) => ({
  item_code: quote.item_code,
  rate: quote.unit_total,
  qty,
  meta: { custom: { ...quote.spesifikasi, qty }, item_name: quote.item_name || quote.item_code },
});

// Baris keranjang ber-`custom` dipisah saat bayar: jadi Sales Order; sisanya invoice POS biasa.
export const splitCart = (items) => ({
  custom: items.filter((i) => i.custom),
  ready: items.filter((i) => !i.custom),
});

// DP minimal = ceil(total x persen / 100) dalam rupiah; hitung dengan bilangan bulat (persen dalam 1/100 %) agar bebas galat float.
export const dpMinimum = (total, persen) => Math.floor((Math.round(total) * Math.round(persen * 100) + 9999) / 10000);

// Draft asal hanya dikirim bila semua baris custom berasal dari draft yang sama.
export const quotationOf = (customLines) => {
  const first = customLines[0]?.quotation || "";
  return first && customLines.every((l) => l.quotation === first) ? first : "";
};

// Baris yang boleh digabung addItem: bukan custom, bukan serial/batch, kode sama.
export const canMerge = (row, itemCode) =>
  row.item_code === itemCode && !row.custom && !row.has_serial_no && !row.has_batch_no;

// Tambah baris custom: selalu baris baru (spesifikasi berbeda tidak pernah digabung) dengan id unik. `amount` = qty x rate, dibulatkan pemanggil.
export const appendCustomLine = (items, { item_code, rate, qty = 1, meta = {} }, amount, id) => {
  if (!(Number(rate) > 0)) return items;
  return [
    ...items,
    {
      item_code,
      item_name: meta.item_name,
      qty,
      rate,
      amount,
      custom: meta.custom,
      custom_line_id: id,
      quotation: meta.quotation ?? "",
      has_serial_no: false,
      has_batch_no: false,
      serial_no: "",
      batch_no: "",
      is_product_bundle: false,
      item_group: "",
      brand: "",
      variant_of: "",
      discount_amount: 0,
      discount_percentage: 0,
      price_list_rate: rate,
      base_price_list_rate: rate,
      pricing_rules: [],
      item_tax_template: "",
      item_tax_rate: {},
    },
  ];
};

// Pelanggan wajib bernama: kosong atau pelanggan walk-in bawaan POS Profile tidak boleh membuat Sales Order.
export const isNamedCustomer = (customer, walkIn) => !!customer && customer !== walkIn;

// Pelanggan halaman Custom -> keranjang: "set" bila keranjang kosong/walk-in, "conflict" bila keranjang sudah bernama lain, selain itu "keep".
export const cartCustomerAction = (cartCustomer, pageCustomer, walkIn) => {
  if (!pageCustomer || pageCustomer === cartCustomer) return "keep";
  return isNamedCustomer(cartCustomer, walkIn) ? "conflict" : "set";
};

const qtyOf = (form) => Math.max(1, Number(form.qty) || 1);

const sofaDipanSpecs = (form, catalog) => {
  const model = catalog?.models?.find((m) => m.item_code === form.model);
  if (!model || !form.bahan) return { specs: [] };
  const bahan = catalog.bahan.find((b) => b.item_code === form.bahan);
  if (bahan?.warna.length && !form.warna) return { specs: [] };
  const base = { kategori: form.kategori, model: form.model, bahan: form.bahan, warna: form.warna, qty: qtyOf(form) };
  if (model.jenis === "dipan") {
    if (!(Number(form.lebar) > 0)) return { specs: [] };
    return { specs: [{ ...base, lebar: Number(form.lebar), laci: Number(form.laci) || 0, kolam: form.kolam, bongkar_pasang: form.bongkar_pasang }] };
  }
  if (model.jenis === "aksesori") return { specs: [base] };
  try {
    const sets = parseSets(form.sets);
    const tunggal = Number(form.tunggal) || 0;
    return { specs: sets.length || tunggal ? [{ ...base, sets, tunggal }] : [] };
  } catch (e) {
    return { specs: [], setsError: e.message };
  }
};

const springbedSpecs = (form, catalog) => {
  const lebar = Number(form.lebar);
  if (!form.kain || !(lebar > 0)) return { specs: [] };
  const qty = qtyOf(form);
  const specs = [{ kategori: "Springbed", kain: form.kain, lebar, twin: !!form.twin, qty }];
  const dipan = catalog?.dipan?.find((d) => d.item_code === form.dipan);
  if (form.dipan && !form.twin && (!dipan || dipanAvailable(dipan, catalog, lebar))) {
    specs.push({
      kategori: "Dipan Springbed", model: form.dipan, lebar, qty,
      laci: Number(form.laci) || 0, kolam: !!form.kolam, sandaran_kayu: !!form.sandaran_kayu,
      kancing: !!form.kancing, single_bed_knitting: !!form.single_bed_knitting, springbed: "",
    });
  }
  return { specs };
};

// Form -> spec untuk server (0-2 spec). Harga tidak dihitung di sini.
export const specsFromForm = (form, catalog) => {
  if (form.kategori === "Springbed") return springbedSpecs(form, catalog);
  if (form.kategori === "Kasur") return { specs: form.item ? [{ kategori: "Kasur", item: form.item, qty: qtyOf(form) }] : [] };
  return sofaDipanSpecs(form, catalog);
};

// Hanya untuk tampilan: ukuran baku terkecil >= lebar; di atas maksimum non-twin memakai maksimum, twin tidak valid. Server tetap penentu harga.
const baseSize = (catalog, lebar, twin) => {
  const sizes = twin ? catalog.ukuran_twin : catalog.ukuran;
  return sizes.find((s) => s >= lebar) ?? (twin ? null : sizes[sizes.length - 1]);
};

export const kainAvailable = (kain, catalog, lebar, twin) => {
  const width = Number(lebar);
  if (!(width > 0)) return true;
  const base = baseSize(catalog, width, twin);
  return base != null && (twin ? kain.ukuran_twin : kain.ukuran).includes(base);
};

// Dipan tanpa harga untuk ukuran dasar lebar ini nonaktif (non-twin).
export const dipanAvailable = (dipan, catalog, lebar) => {
  const width = Number(lebar);
  if (!(width > 0)) return true;
  const base = baseSize(catalog, width, false);
  return base != null && dipan.ukuran.includes(base);
};
