import axios from "./config";

// Produk custom (inkasakti_theme.custom_order.api). Harga selalu dihitung server.
const URL = "/api/method/inkasakti_theme.custom_order.api.";
const get = async (fn, params) => (await axios.get(URL + fn, { params })).data.message;
const post = async (fn, data) => (await axios.post(URL + fn, data)).data.message;

export const getCatalog = (kategori) => get("get_catalog", { kategori });
export const quote = (spec) => post("quote", { spec });
export const saveDraft = (lines, customer, quotation = null) => post("save_draft", { lines, customer, quotation });
export const listDrafts = () => get("list_drafts");
export const loadDraft = (name) => get("load_draft", { quotation: name });
export const createOrder = (payload) => post("create_order", { payload });
export const cancelOrder = (salesOrder, penyebab, modeOfPayment = null) =>
  post("cancel_custom_order", { sales_order: salesOrder, penyebab, mode_of_payment: modeOfPayment });
export const getCheckoutSettings = () => get("get_checkout_settings");
