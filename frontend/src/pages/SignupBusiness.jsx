import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

const slugify = (s) =>
  s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");

export default function SignupBusiness() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    business_name: "",
    slug: "",
    timezone: "Asia/Kolkata",
    owner_name: "",
    email: "",
    password: "",
  });
  const [slugEdited, setSlugEdited] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  function setName(e) {
    const value = e.target.value;
    setForm((f) => ({ ...f, business_name: value, slug: slugEdited ? f.slug : slugify(value) }));
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const data = await api("/auth/signup-business", { method: "POST", body: form });
      login(data);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="panel narrow stack" onSubmit={submit}>
      <h1>Create your booking page</h1>
      <label>
        Business name
        <input value={form.business_name} onChange={setName} required minLength={2} />
      </label>
      <label>
        Your booking link
        <input
          value={form.slug}
          onChange={(e) => {
            setSlugEdited(true);
            setForm((f) => ({ ...f, slug: slugify(e.target.value) }));
          }}
          required
          minLength={3}
        />
        <small className="muted">
          Customers will visit {window.location.origin}/b/{form.slug || "your-name"}
        </small>
      </label>
      <label>
        Timezone
        <input value={form.timezone} onChange={set("timezone")} required />
        <small className="muted">For example Asia/Kolkata, Europe/London, America/New_York</small>
      </label>
      <label>
        Your name
        <input value={form.owner_name} onChange={set("owner_name")} required minLength={2} />
      </label>
      <label>
        Email
        <input type="email" value={form.email} onChange={set("email")} required />
      </label>
      <label>
        Password
        <input type="password" value={form.password} onChange={set("password")} required minLength={8} />
        <small className="muted">At least 8 characters</small>
      </label>
      {error && <p className="error">{error}</p>}
      <button className="button" disabled={busy}>
        {busy ? "Creating..." : "Create booking page"}
      </button>
    </form>
  );
}
