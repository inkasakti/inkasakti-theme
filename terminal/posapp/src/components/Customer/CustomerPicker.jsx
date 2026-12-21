import { useState } from "react";
import { LinkField } from "../common";
import NewCustomerModal from "./NewCustomerModal";
import usePOSSessionStore from "../../store/posSessionStore";
import { useTranslation } from "../../translation";

// Pemilih pelanggan POS (LinkField + pelanggan baru), dipakai Keranjang dan halaman Custom.
// onChange(name, label); onCreated(doc, address) setelah pelanggan baru dibuat (pemilihannya sudah lewat onChange).
const CustomerPicker = ({ value, label, onChange, onCreated, delivery = false, disabled }) => {
  const { __ } = useTranslation();
  const customerGroups = usePOSSessionStore((s) => s.customerGroups);
  const [showNew, setShowNew] = useState(false);

  // POS Profile customer_groups restriction (PP-05): empty = unrestricted.
  const filters = customerGroups.length ? { customer_group: ["in", customerGroups] } : undefined;

  return (
    <>
      <LinkField
        label={__("Customer")}
        doctype="Customer"
        value={value}
        displayValue={value ? label : ""}
        filters={filters}
        placeholder={__("Search customer...")}
        disabled={disabled}
        actionIcon="bi-person-plus"
        actionTitle={__("New customer")}
        onAction={() => setShowNew(true)}
        onChange={(name, option) => onChange(name ?? "", option?.description || option?.value || "")}
        renderOption={(option) => (
          <div className="d-flex align-items-center gap-2">
            <div className="pos-avatar" style={{ width: 28, height: 28 }}>
              {(option.description || option.value)?.slice(0, 2).toUpperCase()}
            </div>
            <div>
              <div className="pos-link-option-label">{option.description || option.value}</div>
              {option.description && <div className="pos-link-option-desc">{option.value}</div>}
            </div>
          </div>
        )}
      />
      {showNew && (
        <NewCustomerModal
          delivery={delivery}
          onClose={() => setShowNew(false)}
          onCreated={(doc, address) => {
            onChange(doc.name, doc.customer_name || doc.name);
            onCreated?.(doc, address);
            setShowNew(false);
          }}
        />
      )}
    </>
  );
};

export default CustomerPicker;
