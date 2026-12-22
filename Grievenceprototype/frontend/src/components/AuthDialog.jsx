import { useState } from "react";
import { ArrowRight, Eye, EyeOff, ShieldCheck, X, Zap } from "lucide-react";

export default function AuthDialog({ mode, onClose, onModeChange, onLogin, onRegister }) {
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    username: "",
    password: "",
    email: "",
    full_name: "",
  });
  const isRegister = mode === "register";

  function update(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      if (isRegister) await onRegister(form);
      else await onLogin({ username: form.username, password: form.password });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className="auth-dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button className="dialog-close icon-button" onClick={onClose} aria-label="Close"><X size={19} /></button>
        <div className="auth-brand"><span className="brand-mark"><Zap size={19} fill="currentColor" /></span> urja sathi</div>
        <span className="auth-icon"><ShieldCheck size={23} /></span>
        <p className="section-kicker">{isRegister ? "YOUR SERVICE ACCOUNT" : "WELCOME BACK"}</p>
        <h2 id="auth-title">{isRegister ? "Let’s get you connected." : "Good to see you again."}</h2>
        <p className="auth-description">{isRegister ? "Create an account to raise and follow your electricity complaints." : "Sign in to follow your complaint updates and service history."}</p>
        {error && <div className="form-error">{error}</div>}
        <form className="auth-form" onSubmit={submit}>
          {isRegister && (
            <>
              <label>Full name<input name="full_name" value={form.full_name} onChange={update} autoComplete="name" required maxLength={150} /></label>
              <label>Email address<input name="email" type="email" value={form.email} onChange={update} autoComplete="email" required /></label>
            </>
          )}
          <label>Username<input name="username" value={form.username} onChange={update} autoComplete="username" required maxLength={150} /></label>
          <label>Password<span className="password-field"><input name="password" type={showPassword ? "text" : "password"} value={form.password} onChange={update} autoComplete={isRegister ? "new-password" : "current-password"} required minLength={8} /><button type="button" className="password-toggle" onClick={() => setShowPassword(!showPassword)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></span></label>
          <button className="button button-primary auth-submit" disabled={submitting}>{submitting ? "Please wait…" : isRegister ? "Create my account" : "Sign in"} <ArrowRight size={16} /></button>
        </form>
        <p className="auth-switch">{isRegister ? "Already have an account?" : "New to Urja Sathi?"} <button onClick={() => { setError(""); onModeChange(isRegister ? "login" : "register"); }}>{isRegister ? "Sign in" : "Create an account"}</button></p>
        <p className="auth-privacy">Your account is used only to manage your service requests.</p>
      </section>
    </div>
  );
}
