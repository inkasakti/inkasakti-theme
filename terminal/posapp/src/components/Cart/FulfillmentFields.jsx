import { useEffect, useState } from "react";
import { fetchDutyCashiers } from "../../api/Invoice";
import useCartStore from "../../store/cartStore";
import { fetchCustomerAddresses } from "../../api/Customer";
import AddressModal from "../Customer/AddressModal";
import Icon from "../common/Icon";

// The radios belong to the Pay form (`form` attribute), so the browser's own required check runs before payment opens.
export const PAY_FORM_ID = "ik-pos-pay";

const MODES = [
  { value: "Dikirim", label: "Ya, dikirim" },
  { value: "Ambil Sendiri", label: "Tidak, ambil sendiri" },
];

const NO_ADDRESSES = [];
const NEW_SHIPPING = { address_type: "Shipping", country: "Indonesia", is_shipping_address: 1 };

const addressLine = (a) => [a.address_line1, a.address_line2, a.city, a.state, a.pincode].filter(Boolean).join(", ") || a.name;

// Pickup or delivery. Name and phone come from the Customer, the delivery address from its Address records.
export default function FulfillmentFields({ customer, customerName, mobile, walkIn }) {
  const data = useCartStore((state) => state.fulfillment);
  const [cashiers, setCashiers] = useState([]);
  useEffect(() => { fetchDutyCashiers().then(setCashiers); }, []);
  const mode = data.custom_ik_pos_fulfillment || "";
  const selected = data.shipping_address_name || "";
  const [loaded, setLoaded] = useState({ key: "", rows: [] });
  const [adding, setAdding] = useState(false);

  const set = (values) => useCartStore.setState(({ fulfillment }) => ({ fulfillment: { ...fulfillment, ...values } }));

  const named = !!customer && !walkIn;
  // Addresses are fetched per customer, only for a delivery; `loaded.key` says whose rows they are.
  const key = mode === "Dikirim" && named ? customer : "";
  useEffect(() => {
    if (!key) return undefined;
    let live = true;
    fetchCustomerAddresses(key)
      .then((rows) => live && setLoaded({ key, rows: rows.filter((row) => !row.disabled) }))
      .catch(() => live && setLoaded({ key, rows: [] }));
    return () => {
      live = false;
    };
  }, [key]);
  const loading = !!key && loaded.key !== key;
  const addresses = loaded.key === key ? loaded.rows : NO_ADDRESSES;

  // Keep the chosen address only while it belongs to this customer; otherwise take its shipping or primary one.
  useEffect(() => {
    if (mode !== "Dikirim" || loading) return;
    if (addresses.some((row) => row.name === selected)) return;
    const pick = addresses.find((row) => row.is_shipping_address) ?? addresses.find((row) => row.is_primary_address) ?? addresses[0];
    if ((pick?.name || "") !== selected) set({ shipping_address_name: pick?.name || "" });
  }, [mode, loading, addresses, selected]);

  return (
    <fieldset className="ik-pos-fulfillment">
      <legend className="pos-field-label">
        Dikirim ke alamat?<span className="pos-field-required">*</span>
      </legend>
      <div className="ik-segmented" role="radiogroup">
        {MODES.map((option) => (
          <label key={option.value} className={mode === option.value ? "active" : ""}>
            <input
              type="radio"
              name="custom_ik_pos_fulfillment"
              form={PAY_FORM_ID}
              required
              value={option.value}
              checked={mode === option.value}
              onChange={() => set({
                custom_ik_pos_fulfillment: option.value,
                ...(option.value === "Ambil Sendiri" && { shipping_address_name: "" }),
              })}
            />
            {option.label}
          </label>
        ))}
      </div>

      {mode && named && (
        <div className="ik-pos-recipient">
          <div className="ik-pos-recipient-row">
            <Icon name="user" />
            <span>
              <strong>{customerName || customer}</strong>
              {mobile ? <small>{mobile}</small> : <small className="ik-pos-warn">Nomor HP belum ada di data pelanggan</small>}
            </span>
          </div>

          {mode === "Dikirim" && (loading ? (
            <small className="ik-pos-muted">Memuat alamat…</small>
          ) : (
            <>
              {addresses.length > 1 && (
                <select
                  className="form-select form-select-sm"
                  aria-label="Alamat pengiriman"
                  value={selected}
                  onChange={(event) => set({ shipping_address_name: event.target.value })}
                >
                  {addresses.map((row) => (
                    <option key={row.name} value={row.name}>{addressLine(row)}</option>
                  ))}
                </select>
              )}
              {addresses.length === 1 && (
                <div className="ik-pos-recipient-row">
                  <Icon name="map-pin" />
                  <span>{addressLine(addresses[0])}</span>
                </div>
              )}
              {addresses.length === 0 && <small className="ik-pos-warn">Pelanggan ini belum punya alamat.</small>}
              <button type="button" className="ik-pos-add-address" onClick={() => setAdding(true)}>
                <Icon name="plus" /> Tambah alamat
              </button>
            </>
          ))}
        </div>
      )}
      {mode && !named && (
        <small className="ik-pos-muted">Pilih atau buat pelanggan di bawah. Nama dan nomor HP diambil dari data pelanggan.</small>
      )}

      {cashiers.length > 0 && (
        <label className="pos-field-label d-block mt-2">
          Kasir bertugas<span className="pos-field-required">*</span>
          <select
            className="form-select form-select-sm mt-1"
            form={PAY_FORM_ID}
            required
            value={data.custom_kasir_bertugas || ""}
            onChange={(event) => set({ custom_kasir_bertugas: event.target.value })}
          >
            <option value="">Pilih kasir bertugas</option>
            {cashiers.map((name) => <option key={name}>{name}</option>)}
          </select>
        </label>
      )}

      {adding && (
        <AddressModal
          customerName={customer}
          address={NEW_SHIPPING}
          onClose={() => setAdding(false)}
          onSaved={(saved) => {
            setLoaded((prev) => ({ key, rows: [...(prev.key === key ? prev.rows : []), saved] }));
            set({ shipping_address_name: saved.name });
            setAdding(false);
          }}
        />
      )}
    </fieldset>
  );
}
