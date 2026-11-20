import { useCallback, useEffect, useState } from "react";
import { api, dateTimeIn, money } from "../api.js";
import { useAuth } from "../auth.jsx";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function Dashboard() {
  const { session } = useAuth();
  const isOwner = session.role === "owner";
  const tabs = isOwner ? ["Bookings", "Services", "Team", "Analytics"] : ["Bookings"];
  const [tab, setTab] = useState("Bookings");
  const [me, setMe] = useState(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api("/auth/me", { token: session.token }).then(setMe).catch(() => {});
  }, [session.token]);

  const link = `${window.location.origin}/b/${session.slug}`;

  return (
    <div className="dashboard">
      <div className="dash-head">
        <div>
          <h1>{me ? me.business_name : "Dashboard"}</h1>
          <p className="muted">
            Share this link with customers: <strong>{link}</strong>
          </p>
        </div>
        <button
          className="button secondary"
          onClick={() => {
            navigator.clipboard?.writeText(link);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
        >
          {copied ? "Copied" : "Copy link"}
        </button>
      </div>

      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>

      {tab === "Bookings" && <BookingsTab token={session.token} tz={me?.timezone || "Asia/Kolkata"} />}
      {tab === "Services" && <ServicesTab token={session.token} />}
      {tab === "Team" && <TeamTab token={session.token} />}
      {tab === "Analytics" && <AnalyticsTab token={session.token} />}
    </div>
  );
}

function BookingsTab({ token, tz }) {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const params = { page, page_size: 10 };
      if (status) params.status = status;
      setData(await api("/bookings", { token, params }));
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [token, page, status]);

  useEffect(() => {
    load();
  }, [load]);

  async function cancel(id) {
    try {
      await api(`/bookings/${id}/cancel`, { method: "POST", token });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section>
      <div className="row">
        <label className="inline">
          Show
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All bookings</option>
            <option value="confirmed">Confirmed</option>
            <option value="pending">Awaiting payment</option>
            <option value="cancelled">Cancelled</option>
            <option value="expired">Expired</option>
          </select>
        </label>
      </div>
      {error && <p className="error">{error}</p>}
      {data && data.items.length === 0 && (
        <p className="notice">No bookings yet. Share your booking link to get the first one.</p>
      )}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>When</th>
                <th>Customer</th>
                <th>Service</th>
                <th>With</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.items.map((b) => (
                <tr key={b.id}>
                  <td>{dateTimeIn(b.start_at, tz)}</td>
                  <td>{b.customer_name}</td>
                  <td>
                    {b.service_name} <span className="muted">{money(b.price_cents)}</span>
                  </td>
                  <td>{b.staff_name}</td>
                  <td>
                    <span className={`chip ${b.status}`}>{b.status === "pending" ? "awaiting payment" : b.status}</span>
                  </td>
                  <td>
                    {(b.status === "confirmed" || b.status === "pending") && (
                      <button className="link danger" onClick={() => cancel(b.id)}>
                        Cancel
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > data.page_size && (
        <div className="row">
          <button className="button secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>
            Previous
          </button>
          <span className="muted">
            Page {page} of {Math.ceil(data.total / data.page_size)}
          </span>
          <button
            className="button secondary"
            disabled={page * data.page_size >= data.total}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}

function ServicesTab({ token }) {
  const [services, setServices] = useState([]);
  const [form, setForm] = useState({ name: "", duration_minutes: 30, price: 500 });
  const [error, setError] = useState("");

  const load = useCallback(() => api("/services", { token }).then(setServices).catch((e) => setError(e.message)), [token]);
  useEffect(() => {
    load();
  }, [load]);

  async function add(e) {
    e.preventDefault();
    setError("");
    try {
      await api("/services", {
        method: "POST",
        token,
        body: {
          name: form.name,
          duration_minutes: Number(form.duration_minutes),
          price_cents: Math.round(Number(form.price) * 100),
        },
      });
      setForm({ name: "", duration_minutes: 30, price: 500 });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggle(s) {
    await api(`/services/${s.id}`, { method: "PATCH", token, body: { is_active: !s.is_active } });
    load();
  }

  return (
    <section>
      <form className="row wrap" onSubmit={add}>
        <label>
          Service name
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required minLength={2} />
        </label>
        <label>
          Minutes
          <input type="number" min={5} max={480} value={form.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })} required />
        </label>
        <label>
          Price (INR)
          <input type="number" min={0} value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} required />
        </label>
        <button className="button">Add service</button>
      </form>
      {error && <p className="error">{error}</p>}
      {services.length === 0 ? (
        <p className="notice">Add your first service so customers have something to book.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Service</th>
                <th>Length</th>
                <th>Price</th>
                <th>Visible to customers</th>
              </tr>
            </thead>
            <tbody>
              {services.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>{s.duration_minutes} min</td>
                  <td>{money(s.price_cents)}</td>
                  <td>
                    <button className="link" onClick={() => toggle(s)}>
                      {s.is_active ? "Yes. Hide it" : "No. Show it"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function TeamTab({ token }) {
  const [staff, setStaff] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");

  const load = useCallback(
    () =>
      api("/staff", { token })
        .then((list) => {
          setStaff(list);
          setSelected((cur) => cur ?? list[0]?.id ?? null);
        })
        .catch((e) => setError(e.message)),
    [token]
  );
  useEffect(() => {
    load();
  }, [load]);

  async function add(e) {
    e.preventDefault();
    setError("");
    try {
      await api("/staff", { method: "POST", token, body: form });
      setForm({ full_name: "", email: "", password: "" });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section>
      <form className="row wrap" onSubmit={add}>
        <label>
          Name
          <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required minLength={2} />
        </label>
        <label>
          Email
          <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <label>
          Temporary password
          <input type="password" minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        </label>
        <button className="button">Add team member</button>
      </form>
      {error && <p className="error">{error}</p>}

      <div className="row wrap">
        <label className="inline">
          Working hours for
          <select value={selected ?? ""} onChange={(e) => setSelected(Number(e.target.value))}>
            {staff.map((s) => (
              <option key={s.id} value={s.id}>
                {s.full_name} ({s.role})
              </option>
            ))}
          </select>
        </label>
      </div>
      {selected && <HoursEditor key={selected} token={token} staffId={selected} />}
    </section>
  );
}

function HoursEditor({ token, staffId }) {
  const [days, setDays] = useState(DAYS.map(() => ({ on: false, start: "09:00", end: "17:00" })));
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/staff/${staffId}/working-hours`, { token })
      .then((items) => {
        setDays(
          DAYS.map((_, i) => {
            const item = items.find((x) => x.weekday === i);
            return item
              ? { on: true, start: item.start_time.slice(0, 5), end: item.end_time.slice(0, 5) }
              : { on: false, start: "09:00", end: "17:00" };
          })
        );
      })
      .catch((e) => setError(e.message));
  }, [token, staffId]);

  const update = (i, patch) => setDays((d) => d.map((x, idx) => (idx === i ? { ...x, ...patch } : x)));

  async function save() {
    setError("");
    setMessage("");
    const items = days
      .map((d, i) => ({ weekday: i, start_time: d.start, end_time: d.end, on: d.on }))
      .filter((d) => d.on)
      .map(({ on, ...rest }) => rest);
    try {
      await api(`/staff/${staffId}/working-hours`, { method: "PUT", token, body: items });
      setMessage("Working hours saved");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="hours">
      {DAYS.map((name, i) => (
        <div className="hours-row" key={name}>
          <label className="check">
            <input type="checkbox" checked={days[i].on} onChange={(e) => update(i, { on: e.target.checked })} />
            {name}
          </label>
          {days[i].on ? (
            <>
              <input type="time" value={days[i].start} onChange={(e) => update(i, { start: e.target.value })} />
              <span className="muted">to</span>
              <input type="time" value={days[i].end} onChange={(e) => update(i, { end: e.target.value })} />
            </>
          ) : (
            <span className="muted">Not working</span>
          )}
        </div>
      ))}
      {error && <p className="error">{error}</p>}
      {message && <p className="ok">{message}</p>}
      <button className="button" onClick={save}>
        Save working hours
      </button>
    </div>
  );
}

function AnalyticsTab({ token }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/analytics/summary", { token, params: { days: 30 } }).then(setData).catch((e) => setError(e.message));
  }, [token]);

  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Loading...</p>;
  const max = Math.max(1, ...data.confirmed_per_day.map((d) => d.count));
  const s = data.bookings_by_status;

  return (
    <section>
      <div className="stats">
        <div>
          <strong>{money(data.revenue_cents)}</strong>
          <span>booked value, last {data.days} days</span>
        </div>
        <div>
          <strong>{s.confirmed || 0}</strong>
          <span>confirmed</span>
        </div>
        <div>
          <strong>{s.pending || 0}</strong>
          <span>awaiting payment</span>
        </div>
        <div>
          <strong>{(s.cancelled || 0) + (s.expired || 0)}</strong>
          <span>cancelled or expired</span>
        </div>
      </div>

      <h2>Confirmed bookings per day</h2>
      {data.confirmed_per_day.length === 0 ? (
        <p className="notice">Nothing confirmed in this period yet.</p>
      ) : (
        <div className="bars">
          {data.confirmed_per_day.map((d) => (
            <div key={d.day} className="bar" title={`${d.day}: ${d.count}`}>
              <div style={{ height: `${(d.count / max) * 100}%` }} />
              <span>{d.day.slice(5)}</span>
            </div>
          ))}
        </div>
      )}

      <h2>Most booked services</h2>
      {data.top_services.length === 0 ? (
        <p className="muted">No data yet.</p>
      ) : (
        <ol className="plain">
          {data.top_services.map((t) => (
            <li key={t.name}>
              {t.name} <span className="muted">{t.count} bookings</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
