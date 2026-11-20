import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { api, dateTimeIn, money, timeIn, wsUrl } from "../api.js";
import { useAuth } from "../auth.jsx";

const today = () => new Date().toLocaleDateString("en-CA");

export default function BookPage() {
  const { slug } = useParams();
  const { session } = useAuth();
  const isCustomer = session && session.role === "customer" && session.slug === slug;

  const [biz, setBiz] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [staffId, setStaffId] = useState("");
  const [day, setDay] = useState(today());
  const [slots, setSlots] = useState([]);
  const [gone, setGone] = useState([]);
  const [slotsError, setSlotsError] = useState("");
  const [selected, setSelected] = useState("");

  useEffect(() => {
    setBiz(null);
    api(`/public/${slug}`)
      .then((b) => {
        setBiz(b);
        setServiceId(b.services[0]?.id ?? "");
        setStaffId(b.staff[0]?.id ?? "");
      })
      .catch((e) => setLoadError(e.message));
  }, [slug]);

  const previous = useRef([]);
  const loadSlots = useCallback(async () => {
    if (!serviceId || !staffId) return;
    try {
      const data = await api(`/public/${slug}/availability`, {
        params: { service_id: serviceId, staff_id: staffId, date: day },
      });
      const removed = previous.current.filter((s) => !data.slots.includes(s));
      previous.current = data.slots;
      setSlots(data.slots);
      setSlotsError("");
      setSelected((cur) => (data.slots.includes(cur) ? cur : ""));
      if (removed.length) {
        setGone(removed);
        setTimeout(() => setGone([]), 2500);
      }
    } catch (err) {
      setSlotsError(err.message);
    }
  }, [slug, serviceId, staffId, day]);

  useEffect(() => {
    previous.current = [];
    setGone([]);
    loadSlots();
  }, [loadSlots]);

  // Live updates: when anyone books or cancels, reload the grid.
  const latest = useRef({ loadSlots, staffId });
  latest.current = { loadSlots, staffId };
  useEffect(() => {
    let ws;
    try {
      ws = new WebSocket(wsUrl(slug));
      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (String(msg.staff_id) === String(latest.current.staffId)) latest.current.loadSlots();
      };
    } catch {
      /* live updates are optional */
    }
    return () => ws && ws.close();
  }, [slug]);

  if (loadError) return <p className="notice">{loadError}</p>;
  if (!biz) return <p className="muted pad">Loading...</p>;

  const service = biz.services.find((s) => String(s.id) === String(serviceId));
  const tiles = [...new Set([...slots, ...gone])].sort();

  return (
    <div className="book">
      <section className="book-main">
        <h1>{biz.name}</h1>

        {biz.services.length === 0 || biz.staff.length === 0 ? (
          <p className="notice">This business has not finished setting up yet. Please check back soon.</p>
        ) : (
          <>
            <div className="choices">
              <label>
                Service
                <select value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
                  {biz.services.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} · {s.duration_minutes} min · {money(s.price_cents)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                With
                <select value={staffId} onChange={(e) => setStaffId(e.target.value)}>
                  {biz.staff.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.full_name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Day
                <input type="date" min={today()} value={day} onChange={(e) => setDay(e.target.value)} />
              </label>
            </div>

            <h2>Free times</h2>
            {slotsError && <p className="error">{slotsError}</p>}
            {tiles.length === 0 && !slotsError ? (
              <p className="notice">No free times on this day. Try another day or person.</p>
            ) : (
              <div className="slots" role="listbox" aria-label="Free times">
                {tiles.map((iso) => {
                  const isGone = !slots.includes(iso);
                  return (
                    <button
                      key={iso}
                      role="option"
                      aria-selected={selected === iso}
                      disabled={isGone}
                      className={`slot ${selected === iso ? "picked" : ""} ${isGone ? "gone" : ""}`}
                      onClick={() => setSelected(iso)}
                    >
                      {timeIn(iso, biz.timezone)}
                      {isGone && <small>just taken</small>}
                    </button>
                  );
                })}
              </div>
            )}
            <p className="muted small">Times are shown in {biz.timezone} and update as others book.</p>
          </>
        )}
      </section>

      <aside className="book-side">
        <Checkout
          slug={slug}
          biz={biz}
          service={service}
          staffId={staffId}
          selected={selected}
          isCustomer={isCustomer}
          onChanged={loadSlots}
        />
        {isCustomer && <MyBookings token={session.token} tz={biz.timezone} slug={slug} />}
      </aside>
    </div>
  );
}

function Checkout({ slug, biz, service, staffId, selected, isCustomer, onChanged }) {
  const { session } = useAuth();
  const [booking, setBooking] = useState(null);
  const [checkout, setCheckout] = useState(null);
  const [paid, setPaid] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    if (!booking || paid) return;
    const tick = () => {
      const left = Math.max(0, Math.floor((new Date(booking.hold_expires_at) - Date.now()) / 1000));
      setSeconds(left);
      if (left === 0) {
        setBooking(null);
        setCheckout(null);
        setError("Your hold ran out. Pick the time again to book it.");
        onChanged();
      }
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [booking, paid]); // eslint-disable-line react-hooks/exhaustive-deps

  async function hold() {
    setError("");
    setBusy(true);
    try {
      const b = await api("/bookings", {
        method: "POST",
        token: session.token,
        body: { service_id: service.id, staff_id: Number(staffId), start_at: selected },
      });
      setBooking(b);
      const c = await api(`/payments/checkout/${b.id}`, { method: "POST", token: session.token });
      setCheckout(c);
    } catch (err) {
      setError(err.message);
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  async function pay() {
    setError("");
    setBusy(true);
    try {
      // Demo provider: in production this button redirects to Stripe or Razorpay checkout instead.
      const result = await api(`/payments/dev/simulate/${checkout.provider_ref}`, {
        method: "POST",
        token: session.token,
      });
      if (result.status === "confirmed" || result.status === "already_confirmed") setPaid(true);
      else setError("The payment arrived after your hold expired. It will be refunded.");
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setBooking(null);
    setCheckout(null);
    setPaid(false);
    setError("");
  }

  if (paid && booking) {
    return (
      <div className="panel success">
        <h2>You are booked</h2>
        <p>
          {booking.service_name} with {booking.staff_name}
          <br />
          <strong>{dateTimeIn(booking.start_at, biz.timezone)}</strong>
        </p>
        <button className="button secondary" onClick={reset}>
          Book another
        </button>
      </div>
    );
  }

  if (booking && checkout) {
    const mm = String(Math.floor(seconds / 60)).padStart(2, "0");
    const ss = String(seconds % 60).padStart(2, "0");
    return (
      <div className="panel">
        <h2>Time held for you</h2>
        <p>
          {booking.service_name} with {booking.staff_name}
          <br />
          <strong>{dateTimeIn(booking.start_at, biz.timezone)}</strong>
        </p>
        <p className="hold">
          {mm}:{ss} left to pay
        </p>
        {error && <p className="error">{error}</p>}
        <button className="button" disabled={busy} onClick={pay}>
          Pay {money(checkout.amount_cents)} deposit
        </button>
        <p className="muted small">Demo payment. No real money moves.</p>
      </div>
    );
  }

  return (
    <div className="panel">
      <h2>Your booking</h2>
      {selected && service ? (
        <p>
          {service.name}
          <br />
          <strong>{dateTimeIn(selected, biz.timezone)}</strong>
          <br />
          <span className="muted">Deposit {money(Math.max(1, Math.floor((service.price_cents * 30) / 100)))} now</span>
        </p>
      ) : (
        <p className="muted">Pick a free time to continue.</p>
      )}
      {error && <p className="error">{error}</p>}
      {selected && isCustomer && (
        <button className="button" disabled={busy} onClick={hold}>
          {busy ? "Holding..." : "Hold this time"}
        </button>
      )}
      {selected && !isCustomer && <CustomerAuth slug={slug} />}
    </div>
  );
}

function CustomerAuth({ slug }) {
  const { login } = useAuth();
  const [mode, setMode] = useState("signup");
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const data =
        mode === "signup"
          ? await api("/auth/signup-customer", { method: "POST", body: { business_slug: slug, ...form } })
          : await api("/auth/login", { method: "POST", form: { username: form.email, password: form.password } });
      if (data.business_slug !== slug || data.role !== "customer") {
        throw new Error("Please use a customer account for this business.");
      }
      login(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="stack" onSubmit={submit}>
      <p className="muted">{mode === "signup" ? "Create an account to hold this time." : "Log in to hold this time."}</p>
      {mode === "signup" && (
        <label>
          Your name
          <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required minLength={2} />
        </label>
      )}
      <label>
        Email
        <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
      </label>
      <label>
        Password
        <input type="password" minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
      </label>
      {error && <p className="error">{error}</p>}
      <button className="button" disabled={busy}>
        {mode === "signup" ? "Create account" : "Log in"}
      </button>
      <button type="button" className="link" onClick={() => setMode(mode === "signup" ? "login" : "signup")}>
        {mode === "signup" ? "I already have an account" : "I need an account"}
      </button>
    </form>
  );
}

function MyBookings({ token, tz, slug }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");

  const load = useCallback(
    () =>
      api("/bookings", { token, params: { page_size: 10 } })
        .then((d) => setItems(d.items.filter((b) => b.status === "confirmed" || b.status === "pending")))
        .catch((e) => setError(e.message)),
    [token]
  );

  useEffect(() => {
    load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, [load, slug]);

  async function cancel(id) {
    try {
      await api(`/bookings/${id}/cancel`, { method: "POST", token });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="panel">
      <h2>My bookings</h2>
      {error && <p className="error">{error}</p>}
      {items.length === 0 ? (
        <p className="muted">Nothing booked yet.</p>
      ) : (
        <ul className="plain">
          {items.map((b) => (
            <li key={b.id}>
              <strong>{dateTimeIn(b.start_at, tz)}</strong>
              <br />
              {b.service_name} with {b.staff_name}{" "}
              <span className={`chip ${b.status}`}>{b.status === "pending" ? "awaiting payment" : b.status}</span>{" "}
              <button className="link danger" onClick={() => cancel(b.id)}>
                Cancel
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
