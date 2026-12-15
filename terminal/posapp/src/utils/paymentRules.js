// Biaya per metode bayar dan foto bukti transfer (Inkasakti POS Settings).
// Rumus sama dengan inkasakti_theme/pos_payment/fees.py; server tetap menghitung ulang.
// Tanpa import supaya bisa diuji langsung dengan node --test (tests/js/pos_payment_rules.test.mjs).

export const PROOF_FIELD = "custom_ik_bukti_transfer";

// Banker's rounding, sama dengan Frappe/Python (6000.5 → 6000).
export const roundHalfEven = (value, precision = 0) => {
  const factor = 10 ** precision;
  const scaled = Number((Number(value) * factor).toFixed(8));
  const floor = Math.floor(scaled);
  const diff = Number((scaled - floor).toFixed(8));
  let result = floor;
  if (diff > 0.5) result = floor + 1;
  else if (diff === 0.5) result = floor % 2 === 0 ? floor : floor + 1;
  return result / factor;
};

const ruleFor = (mode, rules) => (rules || []).find((r) => r.mode_of_payment === mode);

const toNumber = (value) => parseFloat(value) || 0;

export const describeRule = (rule) =>
  (rule.keterangan || "").trim() || `Biaya layanan ${rule.mode_of_payment} ${Number(rule.biaya_persen)}%`;

const applies = (rule, totalBelanja) =>
  !!rule && toNumber(rule.biaya_persen) > 0 && (!toNumber(rule.minimal_total) || totalBelanja > toNumber(rule.minimal_total));

// payments: baris cart, `amount` = porsi belanja yang dibayar lewat metode itu.
export const computeFees = (totalBelanja, payments, rules, precision = 0) => {
  const lines = [];
  for (const payment of payments || []) {
    const rule = ruleFor(payment.mode_of_payment, rules);
    const porsi = toNumber(payment.amount);
    if (porsi <= 0 || !applies(rule, toNumber(totalBelanja))) continue;
    const biaya = roundHalfEven((porsi * toNumber(rule.biaya_persen)) / 100, precision);
    if (biaya > 0) lines.push({ mode_of_payment: rule.mode_of_payment, porsi, biaya, description: describeRule(rule) });
  }
  return lines;
};

export const totalFees = (lines) => (lines || []).reduce((sum, line) => sum + line.biaya, 0);

export const requiresProof = (mode, rules) => !!ruleFor(mode, rules)?.wajib_foto;

export const missingProofs = (payments, rules) =>
  (payments || [])
    .filter((p) => toNumber(p.amount) > 0 && requiresProof(p.mode_of_payment, rules) && !p[PROOF_FIELD])
    .map((p) => p.mode_of_payment);

// Kelebihan bayar non-tunai (tanpa biaya): tidak bisa jadi kembalian. `cash` = metode berjenis Cash;
// kosong berarti belum dimuat, lalu server yang menolak.
export const nonCashExcess = (total, payments, cash) => {
  if (!cash) return 0;
  const nonCash = (payments || []).reduce((sum, p) => sum + (cash.includes(p.mode_of_payment) ? 0 : toNumber(p.amount)), 0);
  return Math.max(0, Number((nonCash - toNumber(total)).toFixed(2)));
};

// Baris pembayaran untuk Sales Invoice: amount = porsi + biaya.
export const buildPaymentPayload = (payments, lines) =>
  (payments || []).map((payment) => {
    const porsi = toNumber(payment.amount);
    const biaya = (lines || []).find((l) => l.mode_of_payment === payment.mode_of_payment)?.biaya || 0;
    const row = { ...payment, amount: porsi + biaya, custom_ik_porsi: porsi, custom_ik_biaya: biaya };
    if (!row[PROOF_FIELD]) delete row[PROOF_FIELD];
    return row;
  });

// Isi cache perangkat (localStorage) → aturan; `cached` false berarti belum pernah dimuat.
export const parseCachedRules = (raw) => {
  try {
    const data = JSON.parse(raw);
    if (data && Array.isArray(data.rules)) return { rules: data.rules, cash: data.cash, cached: true };
  } catch {
    /* cache rusak: anggap belum ada */
  }
  return { rules: [], cached: false };
};
