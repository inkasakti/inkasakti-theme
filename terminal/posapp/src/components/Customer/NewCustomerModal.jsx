import { _t, useTranslation } from "../../translation";
import { getServerMessage } from "../../utils/serverError";
import { useEffect, useState } from "react";
import { createAddress, createCustomer, fetchCustomerGroups } from "../../api/Customer";
import { Modal, TextField, SelectField, ErrorAlert } from "../common";

// PT Inkasakti sells inside Indonesia only, so territory and country are fixed.
const TERRITORY = "Indonesia";
const COUNTRY = "Indonesia";

const emptyForm = {
  customer_name: "",
  mobile_no: "",
  email_id: "",
  customer_type: "Individual",
  customer_group: "Individual",
  address_line1: "",
  city: "",
  state: "",
  pincode: "",
};

// `delivery`: the sale is shipped (Dikirim), so the customer's shipping address is
// asked for beside the customer fields and saved as a Frappe Address linked to them.
const NewCustomerModal = ({ delivery = false, onClose, onCreated }) => {
  const { __ } = useTranslation();
  const [form, setForm] = useState(emptyForm);
  const [customerGroups, setCustomerGroups] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  // Customer already inserted when only the Address failed, so a retry does not create it twice.
  const [created, setCreated] = useState(null);

  useEffect(() => {
    fetchCustomerGroups().then((data) => setCustomerGroups(data ?? []));
  }, []);

  const update = (field) => (value) => setForm((prev) => ({ ...prev, [field]: value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    const name = form.customer_name.trim();
    const phone = form.mobile_no.trim();
    if (!name || !phone) {
      setError(__("Customer name and mobile number are required"));
      return;
    }
    if (delivery && (!form.address_line1.trim() || !form.city.trim())) {
      setError(__("Address and city are required for delivery"));
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const customer =
        created ??
        (await createCustomer({
          customer_name: name,
          mobile_no: phone,
          email_id: form.email_id.trim(),
          customer_type: form.customer_type,
          customer_group: form.customer_group,
          territory: TERRITORY,
        }));
      if (!customer?.name) throw new Error(__("Failed to create customer"));
      setCreated(customer);

      let address = null;
      if (delivery) {
        address = await createAddress(customer.name, {
          address_title: name,
          address_type: "Shipping",
          address_line1: form.address_line1.trim(),
          city: form.city.trim(),
          state: form.state.trim(),
          pincode: form.pincode.trim(),
          country: COUNTRY,
          phone,
          email_id: form.email_id.trim(),
          is_primary_address: 1,
          is_shipping_address: 1,
        });
      }
      onCreated(customer, address);
    } catch (err) {
      setError(getServerMessage(err) || err?.message || __("Failed to create customer"));
    } finally {
      setSubmitting(false);
    }
  };

  const customerFields = (
    <>
      <TextField
        label={__("Customer Name")}
        required
        autoFocus
        placeholder={__("e.g. Budi Santoso")}
        value={form.customer_name}
        onChange={update("customer_name")}
        disabled={!!created}
      />
      <TextField
        label={__("Mobile No")}
        required
        type="tel"
        inputMode="tel"
        placeholder="08xxxxxxxxxx"
        value={form.mobile_no}
        onChange={update("mobile_no")}
        disabled={!!created}
      />
      <TextField
        label={__("Email")}
        help={__("Optional")}
        type="email"
        placeholder={__("e.g. customer@example.com")}
        value={form.email_id}
        onChange={update("email_id")}
        disabled={!!created}
      />
      <TextField label={__("Territory")} value={TERRITORY} disabled readOnly icon="lock" />
      <div className="row g-3">
        <div className="col-6">
          <SelectField
            label={__("Customer Type")}
            value={form.customer_type}
            onChange={update("customer_type")}
            options={[_t("Individual"), _t("Company")]}
            disabled={!!created}
          />
        </div>
        <div className="col-6">
          <SelectField
            label={__("Customer Group")}
            value={form.customer_group}
            onChange={update("customer_group")}
            options={(customerGroups.length ? customerGroups : [{ name: "Individual" }]).map((g) => ({
              label: g.name,
              value: g.name,
            }))}
            disabled={!!created}
          />
        </div>
      </div>
    </>
  );

  return (
    <Modal
      title={__("New Customer")}
      subtitle={delivery ? __("Delivered order: the shipping address is saved to the customer.") : __("Add a new customer to bill this sale against.")}
      size={delivery ? "lg" : undefined}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="pos-btn pos-btn-secondary" onClick={onClose}>
            {__("Cancel")}
          </button>
          <button type="submit" form="ik-new-customer" className="pos-btn pos-btn-primary" disabled={submitting}>
            {submitting ? (
              <>
                <span className="spinner-border spinner-border-sm" role="status" />
                {__("Creating…")}
              </>
            ) : (
              __("Create Customer")
            )}
          </button>
        </>
      }
    >
      <form id="ik-new-customer" onSubmit={handleSubmit} noValidate>
        <ErrorAlert message={error} />
        {delivery ? (
          <div className="row g-4">
            <section className="col-md-6" aria-label={__("Customer")}>
              <h6 className="ik-form-section">{__("Customer")}</h6>
              {customerFields}
            </section>
            <section className="col-md-6" aria-label={__("Shipping Address")}>
              <h6 className="ik-form-section">{__("Shipping Address")}</h6>
              <TextField
                multiline
                label={__("Address")}
                required
                rows={3}
                placeholder={__("Street, house number, RT/RW, village")}
                value={form.address_line1}
                onChange={update("address_line1")}
              />
              <div className="row g-3">
                <div className="col-6">
                  <TextField label={__("City/Town")} required value={form.city} onChange={update("city")} />
                </div>
                <div className="col-6">
                  <TextField label={__("Postal Code")} inputMode="numeric" value={form.pincode} onChange={update("pincode")} />
                </div>
              </div>
              <TextField label={__("State/Province")} value={form.state} onChange={update("state")} />
              <TextField label={__("Country")} value={COUNTRY} disabled readOnly icon="lock" />
            </section>
          </div>
        ) : (
          customerFields
        )}
      </form>
    </Modal>
  );
};

export default NewCustomerModal;
