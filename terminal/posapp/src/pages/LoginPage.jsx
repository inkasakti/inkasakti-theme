import Icon from "../components/common/Icon";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import useAuthStore from "../store/authStore";
import { useTranslation } from "../translation";
import { TextField } from "../components/common";

const LoginPage = () => {
  const { __ } = useTranslation();
  const navigate = useNavigate();
  const login = useAuthStore((s) => s.login);
  const error = useAuthStore((s) => s.error);

  const [usr, setUsr] = useState("");
  const [pwd, setPwd] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [fieldError, setFieldError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!usr || !pwd) {
      setFieldError(__("Username and password are required"));
      return;
    }
    setFieldError("");
    setSubmitting(true);

    const success = await login(usr, pwd);
    if (!success) {
      setSubmitting(false);
      return;
    }

    setSubmitting(false);
    navigate("/posapp/terminal", { replace: true });
  };

  const displayError = fieldError || error;

  return (
    <div className="pos-login-shell">
      <div className="pos-login-card">
        {/* ── Brand panel ── */}
        <div className="pos-login-brand-panel">
          <div>
            <img src="/assets/inkasakti_theme/brand/logo-horizontal-on-dark.png" alt="Inkasakti" width="192" />
            <h1 className="pos-login-heading">Terminal Kasir</h1>
          </div>
        </div>
        {/* ── Form panel ── */}
        <div className="pos-login-form-panel">
          <div className="pos-login-form-inner">
            <h2 className="pos-login-form-title">{__("Sign in")}</h2>
            <p className="pos-login-form-subtitle">
              {__("Enter your workstation credentials to start a shift.")}
            </p>

            {displayError && (
              <div className="alert alert-danger py-2" style={{ fontSize: 13 }}>
                {displayError}
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <TextField
                label={__("Email or username")}
                placeholder="cashier@storefront.com"
                icon="bi-person"
                value={usr}
                onChange={setUsr}
                disabled={submitting}
                autoFocus
              />

              <TextField
                label={__("Password")}
                placeholder={__("Enter your password")}
                type={showPwd ? "text" : "password"}
                icon="bi-lock"
                trailingIcon={showPwd ? "bi-eye-slash" : "bi-eye"}
                trailingIconLabel={showPwd ? __("Hide password") : __("Show password")}
                onTrailingIconClick={() => setShowPwd((v) => !v)}
                value={pwd}
                onChange={setPwd}
                disabled={submitting}
              />

              <button
                type="submit"
                className="pos-btn pos-btn-primary w-100"
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <span className="spinner-border spinner-border-sm" role="status" />
                    {__("Signing in…")}
                  </>
                ) : (
                  <>
                    {__("Sign in")} <Icon name="arrow-right" />
                  </>
                )}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
