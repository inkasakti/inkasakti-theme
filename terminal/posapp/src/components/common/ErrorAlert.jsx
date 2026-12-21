// Inline error banner shown below a page/section header after a failed save or fetch.
// `variant="warning"` for a non-blocking heads-up instead of a failure. `children` = optional action (e.g. a Retry button).
const ErrorAlert = ({ message, className = "", variant = "danger", children }) => {
  if (!message) return null;
  const layout = children ? "d-flex align-items-center justify-content-between gap-2 " : "";
  return (
    <div className={`alert alert-${variant} py-2 ${layout}${className}`.trim()} role="alert">
      <span>{message}</span>
      {children}
    </div>
  );
};

export default ErrorAlert;
