import { useId, useLayoutEffect, useRef, useState } from "react";
import usePOSSessionStore from "../../store/posSessionStore";
import { amountToText, caretAfterGrouping, groupTypedAmount, parseTypedAmount } from "../../utils/number";
import FieldShell from "./FieldShell";

/**
 * Number field prefixed with the active shift's currency symbol, resolved from
 * the open POS Profile's currency (see posSessionStore.loadProfileDetails).
 * Pass `currency` to override (e.g. a multi-currency price list), otherwise it
 * follows the currently open till.
 *
 * Thousands separators appear while typing, so this is a text input (type="number"
 * can't show them) with inputMode="decimal" for the number keypad. `onChange` still
 * gets a Number, or "" when empty.
 */
const CurrencyField = ({
  label,
  value,
  onChange,
  placeholder = "0",
  min,
  required,
  disabled,
  readOnly,
  error,
  help,
  size = "sm",
  currency,
  className = "",
  ...rest
}) => {
  const id = useId();
  const storeSymbol = usePOSSessionStore((s) => s.currencySymbol);
  const symbol = currency ?? storeSymbol;
  const numberFormat = usePOSSessionStore((s) => s.numberFormat);
  const invalidClass = error ? "is-invalid" : "";

  // What was typed is kept as long as it still stands for `value`, so "1.500," survives a render.
  const [draft, setDraft] = useState(null);
  const text =
    draft !== null && Number(parseTypedAmount(draft, numberFormat)) === Number(value ?? 0)
      ? draft
      : amountToText(value, numberFormat);

  const inputRef = useRef(null);
  const caretRef = useRef(null);
  useLayoutEffect(() => {
    if (caretRef.current === null) return;
    inputRef.current?.setSelectionRange(caretRef.current, caretRef.current);
    caretRef.current = null;
  });

  const handleChange = (e) => {
    const raw = e.target.value;
    const next = groupTypedAmount(raw, numberFormat, !(min >= 0));
    caretRef.current = caretAfterGrouping(raw, e.target.selectionStart ?? raw.length, next, numberFormat);
    setDraft(next);
    onChange?.(parseTypedAmount(next, numberFormat));
  };

  return (
    <FieldShell label={label} htmlFor={id} required={required} error={error} help={help}>
      <div className={`input-group input-group-${size}`}>
        <span className="input-group-text">{symbol}</span>
        <input
          id={id}
          ref={inputRef}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          className={`form-control ${invalidClass} ${className}`}
          placeholder={placeholder}
          value={text}
          onChange={handleChange}
          disabled={disabled}
          readOnly={readOnly}
          required={required}
          {...rest}
        />
      </div>
    </FieldShell>
  );
};

export default CurrencyField;
