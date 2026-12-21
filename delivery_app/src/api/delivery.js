import axios, { method } from "./client";

const A = "inkasakti_theme.delivery.api.";
const F = "inkasakti_theme.delivery.fleet.";
const get = (name, params) => axios.get(method(name), { params }).then((r) => r.data.message);
const post = (name, body) => axios.post(method(name), body).then((r) => r.data.message);

export const login = (usr, pwd) => axios.post(method("login"), { usr, pwd }).then((r) => r.data);
export const logout = () => axios.post(method("logout"));

export const getBoot = () => get(`${A}get_boot`);
export const listQueue = (search = "", includeUnreadyCustom = 0) => get(`${A}list_queue`, { search, include_unready_custom: includeUnreadyCustom });
export const setCustomReady = (salesOrder, ready) => post(`${A}set_custom_ready`, { sales_order: salesOrder, ready });
export const createTrip = (payload) => post(`${A}create_trip`, { payload });
export const listTrips = (status = "active", mineOnly = 0) => get(`${A}list_trips`, { status, mine_only: mineOnly });
export const getTrip = (name) => get(`${A}get_trip`, { name });
export const approveTrip = (trip) => post(`${A}approve_trip`, { trip });
export const departTrip = (trip) => post(`${A}depart_trip`, { trip });
export const cancelTrip = (trip, alasan) => post(`${A}cancel_trip`, { trip, alasan });

export const listFleet = () => get(`${F}list_fleet`);
export const saveVehicle = (payload) => post(`${F}save_vehicle`, { payload });
export const saveDriver = (payload) => post(`${F}save_driver`, { payload });

// Offline-queueable actions: one sender per outbox type, same body the queue stored.
const SENDERS = {
	checklist: (p) => post(`${A}update_checklist`, p),
	deliver_stop: (p) => post(`${A}deliver_stop`, p),
	record_field_payment: (p) => post(`${A}record_field_payment`, p),
	complete_trip: (p) => post(`${A}complete_trip`, p),
};
// biaya_metode is only the local preview; the server recomputes the fee itself.
export const sendAction = (item) => {
	const { biaya_metode: _preview, ...payload } = item.payload;
	return SENDERS[item.type]({ ...payload, trip: item.trip, client_key: item.client_key });
};

// Authenticated file fetch for the BBM barcode (private file), kept as a blob for offline use.
export const fetchBlob = (url) => axios.get(url, { responseType: "blob" }).then((r) => r.data);
