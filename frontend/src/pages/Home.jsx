import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

export default function Home() {
  const [slug, setSlug] = useState("");
  const navigate = useNavigate();

  function go(e) {
    e.preventDefault();
    const clean = slug.trim().toLowerCase();
    if (clean) navigate(`/b/${clean}`);
  }

  return (
    <div className="home">
      <section className="home-main">
        <h1>
          Appointments that fill
          <br />
          your calendar on their own.
        </h1>
        <p className="lede">
          Salons, clinics, tutors and gyms share one link. Customers pick a free time, pay a
          deposit, and get a reminder. Nobody can book the same slot twice.
        </p>
        <Link to="/signup" className="button">
          Create your booking page
        </Link>
      </section>

      <section className="home-side">
        <h2>Booking with a business?</h2>
        <form onSubmit={go} className="stack">
          <label>
            Business link name
            <input
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="demo-salon"
              autoComplete="off"
            />
          </label>
          <button className="button secondary">Open booking page</button>
        </form>
      </section>
    </div>
  );
}
