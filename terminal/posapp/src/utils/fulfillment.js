// Why the cart can't be paid yet, or "" when it can. Same rules as inkasakti_theme/pos_delivery.py on submit.
export const fulfillmentProblem = ({ mode, customer, walkIn, mobile, address }) => {
  if (!mode) return "Pilih dikirim atau ambil sendiri.";
  if (!customer || walkIn) return "Pilih atau buat pelanggan dulu. Nama dan nomor HP diambil dari data pelanggan.";
  if (!mobile) return "Nomor HP pelanggan belum ada. Lengkapi di data pelanggan.";
  if (mode === "Dikirim" && !address) return "Pilih atau tambah alamat pengiriman pelanggan.";
  return "";
};
