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
