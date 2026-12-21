import { useState } from "react";
import { useAuth } from "../store/authStore";
import { Field, Notice } from "../components/ui";

export default function LoginPage() {
	const { login, status, expectedUser } = useAuth();
	const [usr, setUsr] = useState(expectedUser || "");
	const [pwd, setPwd] = useState("");
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);

	const submit = async (e) => {
		e.preventDefault();
		setBusy(true);
		setError("");
		try {
			await login(usr, pwd);
		} catch (err) {
			setError(err.message);
		} finally {
			setBusy(false);
		}
	};

	return (
		<main className="login">
			<form className="card login-card" onSubmit={submit}>
				<img className="login-mark" src="/assets/inkasakti_theme/brand/mark.svg" alt="" width="40" height="64" />
				<h1>Inkasakti Delivery</h1>
				{status === "expired" && (
					<Notice tone="info">Sesi habis. Data offline Anda aman. Masuk lagi dengan akun {expectedUser} untuk melanjutkan sinkron.</Notice>
				)}
				<Field label="Email">
					<input type="email" autoComplete="username" value={usr} onChange={(e) => setUsr(e.target.value)} readOnly={status === "expired"} required />
				</Field>
				<Field label="Kata sandi">
					<input type="password" autoComplete="current-password" value={pwd} onChange={(e) => setPwd(e.target.value)} required />
				</Field>
				{error && <Notice tone="danger">{error}</Notice>}
				<button type="submit" className="btn btn-primary" disabled={busy}>
					{busy ? "Masuk…" : "Masuk"}
				</button>
			</form>
		</main>
	);
}
