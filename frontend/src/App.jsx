import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import SignupBusiness from "./pages/SignupBusiness.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import BookPage from "./pages/BookPage.jsx";

function Header() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <header className="topbar">
      <Link to="/" className="brand">
        BookIt
      </Link>
      <nav>
        {session ? (
          <>
            {session.role !== "customer" && <Link to="/dashboard">Dashboard</Link>}
            {session.role === "customer" && <Link to={`/b/${session.slug}`}>My bookings</Link>}
            <button
              className="link"
              onClick={() => {
                logout();
                navigate("/");
              }}
            >
              Log out
            </button>
          </>
        ) : (
          <>
            <Link to="/login">Log in</Link>
            <Link to="/signup" className="pill">
              Create booking page
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}

function Protected({ roles, children }) {
  const { session } = useAuth();
  if (!session) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(session.role)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <>
      <Header />
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<SignupBusiness />} />
          <Route
            path="/dashboard"
            element={
              <Protected roles={["owner", "staff"]}>
                <Dashboard />
              </Protected>
            }
          />
          <Route path="/b/:slug" element={<BookPage />} />
          <Route path="*" element={<p className="notice">That page does not exist.</p>} />
        </Routes>
      </main>
    </>
  );
}
