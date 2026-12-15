import React, { useEffect, useState } from "react";
import { fetchDutyCashiers } from "../../api/Invoice";
import useCartStore from "../../store/cartStore";

export default function FulfillmentFields() {
  const data = useCartStore((state) => state.fulfillment);
  const [cashiers, setCashiers] = useState([]);
  useEffect(() => { fetchDutyCashiers().then(setCashiers); }, []);
  const mode = data.custom_ik_pos_fulfillment || "";
  function change(key, value) {
    useCartStore.setState(({ fulfillment }) => {
      const next = { ...fulfillment, [key]: value };
      if (key === "custom_ik_pos_fulfillment" && value === "Ambil Sendiri") next.custom_ik_pos_address = "";
      return { fulfillment: next };
    });
  }
  function field(key, label, type = "text") {
    const id = "custom_ik_pos_" + key;
    return <label>{label}<input required type={type} value={data[id] || ""}
      onChange={(event) => change(id, event.target.value)}
      onBlur={(event) => change(id, event.target.value.trim())} /></label>;
  }
  return <fieldset className="ik-pos-fulfillment">
    <legend>Pengambilan pesanan</legend>
    {cashiers.length > 0 && <label>Kasir bertugas<select required value={data.custom_kasir_bertugas || ""}
      onChange={(e) => change("custom_kasir_bertugas", e.target.value)}>
      <option value="">Pilih kasir bertugas</option>
      {cashiers.map((name) => <option key={name}>{name}</option>)}
    </select></label>}
    <label>Cara pengambilan<select required value={mode} onChange={(e) => change("custom_ik_pos_fulfillment", e.target.value)}>
      <option value="">Pilih cara pengambilan</option>
      <option>Ambil Sendiri</option><option>Dikirim</option>
    </select></label>
    {mode && <>
      {field("recipient", mode === "Dikirim" ? "Nama penerima" : "Nama pengambil")}
      {field("phone", "Nomor HP", "tel")}
      {mode === "Dikirim" && <label>Alamat pengiriman<textarea required rows={2}
        value={data.custom_ik_pos_address || ""}
        onChange={(e) => change("custom_ik_pos_address", e.target.value)}
        onBlur={(e) => change("custom_ik_pos_address", e.target.value.trim())} /></label>}
    </>}
  </fieldset>;
}
