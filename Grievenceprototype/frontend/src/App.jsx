import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  Bell,
  Check,
  CircleHelp,
  FilePlus2,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  Sparkles,
  X,
  Zap,
} from "lucide-react";
import { api, clearToken, getToken, saveToken } from "./api.js";
import AuthDialog from "./components/AuthDialog.jsx";
import ComplaintDetail from "./components/ComplaintDetail.jsx";
import ComplaintForm from "./components/ComplaintForm.jsx";
import Dashboard from "./components/Dashboard.jsx";
import StaffDesk from "./components/StaffDesk.jsx";
import { formatDate } from "./constants.js";

export default function App() {
  const [user, setUser] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [complaints, setComplaints] = useState([]);
  const [offices, setOffices] = useState([]);
  const [queueOffice, setQueueOffice] = useState("");
  const [page, setPage] = useState("overview");
  const [authOpen, setAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState("login");
  const [activeComplaint, setActiveComplaint] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const loadData = useCallback(async (currentUser = user, office = "") => {
    setError("");
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (office) params.set("office", office);
      const [summary, caseList, officeList] = await Promise.all([
        api.analytics(),
        currentUser ? api.complaints(`?${params}`) : Promise.resolve({ items: [] }),
        currentUser && ["officer", "administrator"].includes(currentUser.role)
          ? api.offices()
          : Promise.resolve({ offices: [] }),
      ]);
      setAnalytics(summary);
      setComplaints(caseList.items);
      setOffices(officeList.offices);
    } catch (requestError) {
      setError(requestError.message);
    }
  }, [user]);

  useEffect(() => {
    let active = true;
    async function initialize() {
      try {
        try {
          const summary = await api.analytics();
          if (active) setAnalytics(summary);
        } catch (requestError) {
          if (active) setError(requestError.message);
        }
        if (getToken()) {
          try {
            const currentUser = await api.me();
            const params = new URLSearchParams({ limit: "100" });
            const [caseList, officeList] = await Promise.all([
              api.complaints(`?${params}`),
              ["officer", "administrator"].includes(currentUser.role)
                ? api.offices()
                : Promise.resolve({ offices: [] }),
            ]);
            if (active) {
              setUser(currentUser);
              setComplaints(caseList.items);
              setOffices(officeList.offices);
            }
          } catch (requestError) {
            if (requestError.status === 401) clearToken();
            if (active) setError(requestError.message);
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    initialize();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(""), 5000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  async function handleLogin(credentials) {
    const tokenResult = await api.login(credentials);
    saveToken(tokenResult.access_token);
    const nextUser = await api.me();
    setUser(nextUser);
    setAuthOpen(false);
    setNotice(`Welcome back, ${nextUser.full_name.split(" ")[0]}.`);
    await loadData(nextUser);
  }

  async function handleRegister(details) {
    await api.register(details);
    await handleLogin({ username: details.username, password: details.password });
  }

  async function handleLogout() {
    clearToken();
    setUser(null);
    setComplaints([]);
    setOffices([]);
    setQueueOffice("");
    setActiveComplaint(null);
    setPage("overview");
    setNotice("You have been signed out.");
    await loadData(null);
  }

  async function openComplaint(id) {
    setActiveComplaint(id);
    try {
      const details = await api.complaint(id);
      setActiveComplaint(details);
      setError("");
    } catch (requestError) {
      setActiveComplaint(null);
      setError(requestError.message);
    }
  }

  async function handleComplaintCreated(payload, file) {
    let complaint = await api.createComplaint(payload);
    let attachmentIssue = "";
    if (file) {
      try {
        await api.uploadAttachment(complaint.id, file);
        complaint = await api.complaint(complaint.id);
      } catch (uploadError) {
        attachmentIssue = ` The complaint was saved, but its attachment or latest updates could not be loaded: ${uploadError.message}`;
      }
    }
    setPage("my-cases");
    await loadData(user);
    setActiveComplaint(complaint);
    setNotice(`Complaint ${complaint.tracking_id} registered.${attachmentIssue}`);
  }

  async function handleStaffUpdated(updated) {
    setActiveComplaint(updated);
    await loadData(user, queueOffice);
    setNotice("Complaint record updated and logged.");
  }

  const activeCase = typeof activeComplaint === "object"
    ? activeComplaint
    : complaints.find((item) => item.id === activeComplaint);
  const canUseOfficerDesk = user && ["officer", "administrator"].includes(user.role);

  function showSignIn(mode = "login") {
    setAuthMode(mode);
    setAuthOpen(true);
    setMobileNavOpen(false);
  }

  function navigate(nextPage) {
    setPage(nextPage);
    setActiveComplaint(null);
    setMobileNavOpen(false);
    setError("");
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); navigate("overview"); }}>
          <span className="brand-mark"><Zap size={21} fill="currentColor" /></span>
          <span className="brand-copy">
            <strong>urja sathi</strong>
            <small>ODISHA · ENERGY CARE</small>
          </span>
        </a>
        <button className="mobile-menu icon-button" aria-label="Toggle navigation" onClick={() => setMobileNavOpen(!mobileNavOpen)}>
          {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
        <nav className={`main-nav ${mobileNavOpen ? "is-open" : ""}`}>
          <button className={page === "overview" ? "nav-link active" : "nav-link"} onClick={() => navigate("overview")}>
            <LayoutDashboard size={16} /> Overview
          </button>
          {user && (
            <button className={page === "my-cases" ? "nav-link active" : "nav-link"} onClick={() => navigate("my-cases")}>
              <Activity size={16} /> My complaints
            </button>
          )}
          {canUseOfficerDesk && (
            <button className={page === "officer" ? "nav-link active" : "nav-link"} onClick={() => navigate("officer")}>
              <ShieldCheck size={16} /> Officer desk
            </button>
          )}
        </nav>
        <div className="header-actions">
          <span className="service-status"><span className="status-dot" /> Services online</span>
          {user ? (
            <div className="user-menu">
              <span className="avatar">{user.full_name?.trim().charAt(0).toUpperCase() || "U"}</span>
              <span className="user-name">{user.full_name.split(" ")[0]}</span>
              <button className="icon-button logout-button" title="Sign out" onClick={handleLogout}><LogOut size={17} /></button>
            </div>
          ) : (
            <button className="button button-outline sign-in-button" onClick={() => showSignIn()}>
              Sign in <ArrowRight size={15} />
            </button>
          )}
        </div>
      </header>

      <main className="page-wrap">
        <div className="eyebrow-line">
          <span>YOUR ELECTRICITY, YOUR VOICE</span>
          <span className="updated-note"><Bell size={13} /> {analytics ? "Live service overview" : "Connecting to service"}</span>
        </div>

        {error && <div className="notice notice-error"><CircleHelp size={17} /> {error}<button onClick={() => loadData()} aria-label="Dismiss error"><X size={16} /></button></div>}

        {page === "overview" && (
          <Dashboard
            analytics={analytics}
            complaints={complaints}
            loading={loading}
            user={user}
            onFileComplaint={() => user ? navigate("file") : showSignIn("register")}
            onSignIn={() => showSignIn("login")}
            onOpenComplaint={(id) => { setPage("my-cases"); void openComplaint(id); }}
          />
        )}

        {page === "file" && user && (
          <ComplaintForm
            onCancel={() => navigate("overview")}
            onSubmit={handleComplaintCreated}
          />
        )}

        {page === "file" && !user && (
          <div className="empty-panel">
            <span className="empty-icon"><ShieldCheck size={25} /></span>
            <h2>Sign in to register your complaint</h2>
            <p>Your account keeps your complaint details and progress together in one secure place.</p>
            <button className="button button-primary" onClick={() => showSignIn("register")}>Create an account <ArrowRight size={16} /></button>
          </div>
        )}

        {page === "my-cases" && (
          <section className="workspace-section">
            <div className="section-heading">
              <div><p className="section-kicker">YOUR SERVICE JOURNEY</p><h1>My complaints</h1><p className="section-subtitle">A clear view of every request you have raised.</p></div>
              {user && <button className="button button-primary" onClick={() => navigate("file")}><FilePlus2 size={17} /> New complaint</button>}
            </div>
            {!user ? (
              <div className="empty-panel"><h2>Sign in to see your complaints</h2><p>Your complaint history is private to your account.</p><button className="button button-primary" onClick={() => showSignIn()}>Sign in</button></div>
            ) : activeCase ? (
              <ComplaintDetail complaint={activeCase} onBack={() => setActiveComplaint(null)} />
            ) : complaints.length ? (
              <div className="case-list">
                {complaints.map((complaint) => (
                  <button className="case-row" key={complaint.id} onClick={() => openComplaint(complaint.id)}>
                    <span className="case-icon"><Zap size={17} /></span>
                    <span className="case-row-copy"><strong>{complaint.title}</strong><small>{complaint.tracking_id} · {complaint.district} · Filed {formatDate(complaint.created_at)}</small></span>
                    <span className={`status-pill status-${complaint.status}`}>{complaint.status.replaceAll("_", " ")}</span>
                    <ArrowRight className="case-arrow" size={17} />
                  </button>
                ))}
              </div>
            ) : (
              <div className="empty-panel"><span className="empty-icon"><FilePlus2 size={25} /></span><h2>No complaints yet</h2><p>When you raise a complaint, its status and updates will appear here.</p><button className="button button-primary" onClick={() => navigate("file")}>File your first complaint</button></div>
            )}
          </section>
        )}

        {page === "officer" && canUseOfficerDesk && (
          <StaffDesk
            complaints={complaints}
            offices={offices}
            officeFilter={queueOffice}
            onOfficeFilterChange={(office) => {
              setQueueOffice(office);
              setActiveComplaint(null);
              void loadData(user, office);
            }}
            selectedComplaint={activeCase}
            onSelect={(id) => setActiveComplaint(id)}
            onUpdate={handleStaffUpdated}
            onRefresh={() => loadData(user, queueOffice)}
          />
        )}

        <footer className="site-footer">
          <div className="footer-brand"><span className="footer-mark"><Zap size={16} /></span><span><strong>urja sathi</strong><small>Better service, together.</small></span></div>
          <span>Prototype for Odisha energy consumers · Not an official government service</span>
          <button className="footer-help" onClick={() => setNotice("For an electrical emergency, stay away from exposed wires and contact your local DISCOM emergency service.")}><CircleHelp size={15} /> Help & safety</button>
        </footer>
      </main>

      {authOpen && (
        <AuthDialog
          mode={authMode}
          onClose={() => setAuthOpen(false)}
          onModeChange={setAuthMode}
          onLogin={handleLogin}
          onRegister={handleRegister}
        />
      )}
      {notice && <div className="toast"><span className="toast-check"><Check size={15} /></span><span>{notice}</span><button aria-label="Dismiss notification" onClick={() => setNotice("")}><X size={15} /></button></div>}
      <div className="made-for"><Sparkles size={12} /> Made for better energy care</div>
    </div>
  );
}
