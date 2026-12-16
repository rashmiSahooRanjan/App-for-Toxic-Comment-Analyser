import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ShieldCheck,
  LogOut,
  LayoutDashboard,
  ScanText,
  History,
  Users,
  FlaskConical,
  Menu,
  X,
  ChevronRight,
  Activity,
  LockKeyhole,
  Sparkles,
  ShieldAlert,
  Languages,
  MessageSquarePlus,
  ClipboardCheck,
  Scale,
  Flag,
  Server,
  Smartphone,
  Download,
} from "lucide-react";
import "./styles.css";
import {
  api,
  checkServerHealth,
  currentUser,
  detectPlatform,
  getServerUrlDisplay,
  logout,
  resetServerUrl,
  saveAuth,
  setServerUrl,
} from "./lib/api.js";
import ModelInsights from "./pages/ModelInsights.jsx";
import ReviewQueue from "./pages/ReviewQueue.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";

if ("serviceWorker" in navigator && window.location.protocol !== "file:") {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  });
}

const labels = {
  toxic: "Toxic",
  severe_toxic: "Severe Toxic",
  obscene: "Obscene",
  threat: "Threat",
  insult: "Insult",
  identity_hate: "Identity Hate",
};

function ServerModal({ open, onClose, onSaved }) {
  const [url, setUrl] = useState(getServerUrlDisplay());
  const [status, setStatus] = useState(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    if (open) {
      setUrl(getServerUrlDisplay());
      setStatus(null);
    }
  }, [open]);

  if (!open) return null;

  const testConnection = async () => {
    setTesting(true);
    setStatus(null);
    try {
      const h = await checkServerHealth(url);
      setStatus({ ok: true, data: h });
    } catch (e) {
      setStatus({ ok: false, error: e.message });
    } finally {
      setTesting(false);
    }
  };

  const save = () => {
    setServerUrl(url);
    onSaved?.();
    onClose();
  };

  const reset = () => {
    resetServerUrl();
    setUrl(getServerUrlDisplay());
    setStatus(null);
    onSaved?.();
  };

  return (
    <div className="modalOverlay" onClick={onClose}>
      <div className="modalCard" onClick={(e) => e.stopPropagation()}>
        <div className="modalHead">
          <div>
            <span className="eyebrow">CROSS-PLATFORM BACKEND</span>
            <h3>Python API &amp; Atlas Server</h3>
          </div>
          <button type="button" className="ghost" onClick={onClose}>
            <X size={18} />
          </button>
        </div>
        <p className="muted" style={{ margin: 0, fontSize: 13 }}>
          On iPhone, Android, Mac, or Windows, enter the Python FastAPI server URL
          (for example <code>http://192.168.1.25:8000</code> on local Wi-Fi or your
          deployed HTTPS URL).
        </p>
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="http://localhost:8000"
        />
        {status && (
          <div className="serverStatusBox">
            {status.ok ? (
              <>
                <b style={{ color: "var(--accent)" }}>
                  Connected ({status.data.status})
                </b>
                <span>
                  MongoDB Atlas:{" "}
                  {status.data.database?.connected
                    ? `Connected (${status.data.database.database})`
                    : status.data.database?.error || "Disconnected"}
                </span>
                <span>
                  ML Model:{" "}
                  {status.data.ml?.modelLoaded ? "Loaded & ready" : "Not loaded"}
                </span>
              </>
            ) : (
              <span style={{ color: "var(--danger)" }}>
                Connection failed: {status.error}
              </span>
            )}
          </div>
        )}
        <div className="modalActions">
          <button type="button" className="ghost" onClick={reset}>
            Reset default
          </button>
          <button
            type="button"
            className="ghost"
            onClick={testConnection}
            disabled={testing}
          >
            {testing ? "Testing…" : "Test connection"}
          </button>
          <button type="button" className="primary" onClick={save}>
            Save server
          </button>
        </div>
      </div>
    </div>
  );
}

function App() {
  const [user, setUser] = useState(currentUser());
  const [page, setPage] = useState("dashboard");
  const [mobile, setMobile] = useState(false);
  const [serverOpen, setServerOpen] = useState(false);
  const [serverHealth, setServerHealth] = useState({ status: "checking" });
  const [installPrompt, setInstallPrompt] = useState(null);
  const platformName = useMemo(() => detectPlatform(), []);

  const refreshHealth = () => {
    checkServerHealth()
      .then((h) => setServerHealth(h))
      .catch(() => setServerHealth({ status: "offline" }));
  };

  useEffect(() => {
    refreshHealth();
    const handler = (e) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const triggerInstall = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    setInstallPrompt(null);
  };

  const nav = useMemo(
    () =>
      user
        ? [
            ["dashboard", "Dashboard", LayoutDashboard],
            ["analyze", "Analyze", ScanText],
            ["history", "History", History],
            ...(user.role !== "user"
              ? [
                  ["research", "Research Lab", FlaskConical],
                  ["review", "Review Queue", ClipboardCheck],
                ]
              : []),
            ...(user.role === "researcher"
              ? [["insights", "Model Insights", Activity]]
              : []),
            ...(user.role === "admin" ? [["users", "Users", Users]] : []),
          ]
        : [],
    [user],
  );

  if (!user)
    return (
      <>
        <Auth
          platformName={platformName}
          onOpenServer={() => setServerOpen(true)}
          installPrompt={installPrompt}
          onInstall={triggerInstall}
          onLogin={(u) => {
            setUser(u);
            setPage("dashboard");
          }}
        />
        <ServerModal
          open={serverOpen}
          onClose={() => setServerOpen(false)}
          onSaved={refreshHealth}
        />
      </>
    );

  return (
    <div className="app">
      {mobile && (
        <div className="mobileBackdrop" onClick={() => setMobile(false)} />
      )}
      <aside className={mobile ? "open" : ""}>
        <div className="brand">
          <div className="brandIcon">
            <ShieldCheck />
          </div>
          <div>
            <b>LinguaShield AI</b>
            <small>{platformName}</small>
          </div>
        </div>
        <nav>
          {nav.map(([id, name, I]) => (
            <button
              className={page === id ? "active" : ""}
              key={id}
              onClick={() => {
                setPage(id);
                setMobile(false);
              }}
            >
              <I size={18} />
              {name}
              <ChevronRight size={14} />
            </button>
          ))}
          <button
            type="button"
            onClick={() => {
              setMobile(false);
              setServerOpen(true);
            }}
          >
            <Server size={18} />
            Server Settings
            <ChevronRight size={14} />
          </button>
        </nav>
        <div className="sideFoot">
          <button
            type="button"
            className={`role profileTrigger ${page === "profile" ? "active" : ""}`}
            onClick={() => {
              setPage("profile");
              setMobile(false);
            }}
            title="View & edit your profile"
          >
            {user.avatar ? (
              <img className="roleAvatarImg" src={user.avatar} alt={user.name} />
            ) : (
              <span>{(user.role || "u")[0].toUpperCase()}</span>
            )}
            <div>
              <b>{user.name}</b>
              <small>{user.role} · Profile</small>
            </div>
            <ChevronRight size={15} className="roleArrow" />
          </button>
          <button
            className="logout"
            onClick={() => {
              logout();
              setUser(null);
            }}
          >
            <LogOut size={17} /> Sign out
          </button>
        </div>
      </aside>
      <main>
        <header>
          <button className="mobileMenu" onClick={() => setMobile(!mobile)}>
            {mobile ? <X /> : <Menu />}
          </button>
          <div>
            <span className="eyebrow">WORKSPACE</span>
            <h2>
              {page === "profile"
                ? "User Profile"
                : nav.find((x) => x[0] === page)?.[1] || "Dashboard"}
            </h2>
          </div>
          <div className="topActions">
            <span className="platformBadge">
              <Smartphone size={13} /> {platformName}
            </span>
            {installPrompt && (
              <button
                type="button"
                className="iconActionBtn"
                onClick={triggerInstall}
              >
                <Download size={14} /> Install App
              </button>
            )}
            <button
              type="button"
              className="topStatus"
              style={{ border: 0 }}
              onClick={() => setServerOpen(true)}
              title="Configure Python Backend URL"
            >
              <span
                className="dot"
                style={{
                  background:
                    serverHealth.status === "ok"
                      ? "var(--accent)"
                      : serverHealth.status === "degraded"
                        ? "var(--warn)"
                        : "var(--danger)",
                }}
              ></span>
              {serverHealth.status === "ok"
                ? "Python + Atlas online"
                : serverHealth.status === "degraded"
                  ? "Service degraded"
                  : "Server offline"}
            </button>
          </div>
        </header>
        <section className="content">
          {page === "dashboard" && (
            <Dashboard
              user={user}
              go={setPage}
              platformName={platformName}
              serverHealth={serverHealth}
            />
          )}
          {page === "analyze" && <Analyze />}
          {page === "history" && <HistoryPage />}
          {page === "research" && <Research />}
          {page === "review" && user.role !== "user" && <ReviewQueue />}
          {page === "insights" && user.role === "researcher" && (
            <ModelInsights />
          )}
          {page === "users" && <UsersPage />}
          {page === "profile" && (
            <ProfilePage user={user} onUpdateUser={setUser} />
          )}
        </section>
      </main>
      <nav className="bottomNav" aria-label="Mobile navigation">
        <button
          type="button"
          className={page === "dashboard" ? "active" : ""}
          onClick={() => setPage("dashboard")}
        >
          <LayoutDashboard size={18} />
          <span>Home</span>
        </button>
        <button
          type="button"
          className={page === "analyze" ? "active" : ""}
          onClick={() => setPage("analyze")}
        >
          <ScanText size={18} />
          <span>Analyze</span>
        </button>
        <button
          type="button"
          className={page === "history" ? "active" : ""}
          onClick={() => setPage("history")}
        >
          <History size={18} />
          <span>History</span>
        </button>
        <button
          type="button"
          className={mobile ? "active" : ""}
          onClick={() => setMobile(!mobile)}
        >
          <Menu size={18} />
          <span>More</span>
        </button>
      </nav>
      <ServerModal
        open={serverOpen}
        onClose={() => setServerOpen(false)}
        onSaved={refreshHealth}
      />
    </div>
  );
}

function Auth({
  onLogin,
  platformName,
  onOpenServer,
  installPrompt,
  onInstall,
}) {
  const [mode, setMode] = useState("login");
  const [resetStep, setResetStep] = useState("request");
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    code: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [devCode, setDevCode] = useState("");
  const [busy, setBusy] = useState(false);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setResetStep("request");
    setError("");
    setNotice("");
    setDevCode("");
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (mode === "forgot") {
        if (resetStep === "request") {
          const d = await api("/auth/forgot-password", {
            method: "POST",
            body: JSON.stringify({ email: form.email }),
          });
          setNotice(d.message);
          setDevCode(d.devResetCode || "");
          setResetStep("verify");
        } else {
          if (form.newPassword !== form.confirmPassword) {
            setError("New password and confirm password do not match");
            return;
          }
          const d = await api("/auth/reset-password", {
            method: "POST",
            body: JSON.stringify({
              email: form.email,
              code: form.code,
              newPassword: form.newPassword,
            }),
          });
          setMode("login");
          setResetStep("request");
          setForm({
            ...form,
            password: "",
            code: "",
            newPassword: "",
            confirmPassword: "",
          });
          setDevCode("");
          setNotice(d.message);
        }
        return;
      }

      const d = await api(`/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          email: form.email,
          password: form.password,
        }),
      });
      saveAuth(d.token, d.user);
      onLogin(d.user);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="auth">
      <div className="authArt">
        <div className="orb"></div>
        <ShieldCheck size={44} />
        <h1>
          Safer conversations,
          <br />
          <em>across every device.</em>
        </h1>
        <p>
          Python FastAPI + MongoDB Atlas + BiLSTM Shield running seamlessly on
          iPhone, Android, Mac, and Windows.
        </p>
        <div className="chips">
          <span>Python FastAPI</span>
          <span>MongoDB Atlas</span>
          <span>iOS · Android · Mac · Win</span>
        </div>
      </div>
      <div className="authCard">
        <div className="authTopBar">
          <div className="brand authBrand">
            <div className="brandIcon">
              <ShieldCheck />
            </div>
            <div>
              <b>LinguaShield</b>
              <small>{platformName}</small>
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            {installPrompt && (
              <button
                type="button"
                className="iconActionBtn"
                onClick={onInstall}
              >
                <Download size={14} /> Install
              </button>
            )}
            <button
              type="button"
              className="iconActionBtn"
              onClick={onOpenServer}
            >
              <Server size={14} /> Server
            </button>
          </div>
        </div>
        <h2>
          {mode === "login"
            ? "Welcome back"
            : mode === "register"
              ? "Create your account"
              : "Reset password"}
        </h2>
        <p className="muted">
          {mode === "login"
            ? "Sign in to your moderation workspace."
            : mode === "register"
              ? "Start analyzing comments with your AI model."
              : "Available for User and Researcher accounts."}
        </p>
        {error && <div className="error">{error}</div>}
        {notice && <div className="authSuccess">{notice}</div>}
        {devCode && (
          <div className="authCodeHint">
            <span>Demo reset code:</span>
            <b>{devCode}</b>
            <button
              type="button"
              className="ghost miniBtn"
              onClick={() => setForm({ ...form, code: devCode })}
            >
              Auto-fill
            </button>
          </div>
        )}
        <form onSubmit={submit}>
          {mode === "register" && (
            <input
              placeholder="Full name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
          )}
          <input
            type="email"
            placeholder="Email address"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            required
          />
          {mode !== "forgot" && (
            <input
              type="password"
              placeholder="Password (8+ characters)"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              minLength="8"
              required
            />
          )}
          {mode === "forgot" && resetStep === "verify" && (
            <>
              <input
                placeholder="6-digit reset code"
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })}
                minLength="6"
                maxLength="6"
                required
              />
              <input
                type="password"
                placeholder="New password (8+ characters)"
                value={form.newPassword}
                onChange={(e) =>
                  setForm({ ...form, newPassword: e.target.value })
                }
                minLength="8"
                required
              />
              <input
                type="password"
                placeholder="Confirm new password"
                value={form.confirmPassword}
                onChange={(e) =>
                  setForm({ ...form, confirmPassword: e.target.value })
                }
                minLength="8"
                required
              />
            </>
          )}
          <button className="primary big" disabled={busy}>
            {busy
              ? "Please wait…"
              : mode === "login"
                ? "Sign in"
                : mode === "register"
                  ? "Create account"
                  : resetStep === "request"
                    ? "Send reset code"
                    : "Update password"}
          </button>
        </form>
        <div className="authLinks">
          {mode === "login" && (
            <button
              type="button"
              className="linkBtn"
              onClick={() => switchMode("forgot")}
            >
              Forgot password?
            </button>
          )}
          {mode === "forgot" && resetStep === "verify" && (
            <button
              type="button"
              className="linkBtn"
              onClick={() => {
                setResetStep("request");
                setError("");
                setNotice("");
              }}
            >
              Request a new code
            </button>
          )}
          <button
            type="button"
            className="linkBtn"
            onClick={() => switchMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login"
              ? "Don't have an account? Create one"
              : mode === "register"
                ? "Already registered? Sign in"
                : "Back to Sign in"}
          </button>
        </div>
      </div>
    </div>
  );
}

function Dashboard({ user, go, platformName, serverHealth }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    api(user.role === "admin" ? "/admin/dashboard" : "/model/health")
      .then(setData)
      .catch(() => {});
  }, [user]);
  return (
    <>
      <div className="hero">
        <div>
          <span className="pill">CROSS-PLATFORM AI MODERATION</span>
          <h1>
            Understand toxicity
            <br />
            <span>before it spreads.</span>
          </h1>
          <p>
            Powered by Python FastAPI, Keras BiLSTM, and MongoDB Atlas — built
            for {platformName} and every device you use.
          </p>
          <button className="primary" onClick={() => go("analyze")}>
            Analyze a comment <ChevronRight size={18} />
          </button>
        </div>
        <div className="heroVisual">
          <div className="scanRing">
            <ShieldCheck size={64} />
            <div className="ringText">
              MODEL
              <br />
              <b>READY</b>
            </div>
          </div>
        </div>
      </div>
      <div className="stats">
        <Stat
          icon={Activity}
          title="Python ML status"
          value={data?.status || serverHealth?.ml?.status || "checking"}
          note="FastAPI + Keras engine"
        />
        <Stat
          icon={Server}
          title="MongoDB Atlas"
          value={serverHealth?.database?.connected ? "Connected" : "Checking"}
          note={serverHealth?.database?.database || "Cloud database"}
        />
        <Stat
          icon={LockKeyhole}
          title="Your role"
          value={user.role}
          note="RBAC protected"
        />
        {user.role === "admin" && (
          <Stat
            icon={Users}
            title="Platform users"
            value={data?.usersCount ?? "—"}
            note={`${data?.predictionsCount ?? 0} predictions`}
          />
        )}
      </div>
      <div className="featureGrid">
        <Feature
          n="01"
          title="Write naturally"
          text="Paste a comment in English, Hinglish, Hindi, Spanish, Arabic, or obfuscated leetspeak. The Python engine runs the exact tokenizer and Shield pipeline."
        />
        <Feature
          n="02"
          title="Explainable signals"
          text="Inspect probability scores across six labels, word-level occlusion heatmaps, evasion normalization, and constructive safe rewrites."
        />
        <Feature
          n="03"
          title="Sync via MongoDB Atlas"
          text="Your prediction history, appeals, researcher benchmarks, and review queue sync instantly across iPhone, Android, Mac, and Windows."
        />
      </div>
    </>
  );
}

function Stat({ icon: I, title, value, note }) {
  return (
    <div className="stat">
      {I && <I size={19} />}
      <small>{title}</small>
      <strong>{value}</strong>
      {note && <span>{note}</span>}
    </div>
  );
}

function Feature({ n, title, text }) {
  return (
    <div className="feature">
      <span>{n}</span>
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}

const QUICK_SAMPLES = [
  {
    label: "Obfuscated slur",
    text: "You are a f*cking id10t and nobody wants to hear your stupid opinion",
  },
  {
    label: "Hinglish code-mix",
    text: "Tu ek number ka chutiya aur bewakoof hai",
  },
  {
    label: "Counterspeech",
    text: "Stop using hate speech, calling someone an idiot is unacceptable.",
  },
  {
    label: "Constructive",
    text: "I see your point, though I think the evaluation metric needs more context.",
  },
];

function Analyze() {
  const [text, setText] = useState("");
  const [parentText, setParentText] = useState("");
  const [showContext, setShowContext] = useState(false);
  const [domainProfile, setDomainProfile] = useState("standard");
  const [enableShield, setEnableShield] = useState(true);
  const [threshold, setThreshold] = useState(0.5);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [appealed, setAppealed] = useState(false);

  const runAnalysis = async (overrideText) => {
    const targetText = overrideText ?? text;
    if (!targetText.trim()) return;
    setLoading(true);
    setAppealed(false);
    try {
      setResult(
        await api("/predictions", {
          method: "POST",
          body: JSON.stringify({
            text: targetText,
            threshold,
            enableShield,
            domainProfile,
            parentText: showContext && parentText.trim() ? parentText : null,
            includeExplainability: true,
            includeRewrite: true,
          }),
        }),
      );
    } catch (e) {
      alert(e.message);
    } finally {
      setLoading(false);
    }
  };

  const applyRewrite = (newText) => {
    setText(newText);
    runAnalysis(newText);
  };

  const handleAppeal = async () => {
    if (!result?.id) return;
    const reason = window.prompt(
      "Why do you think this classification needs human review?",
      "Suspected false positive / context misunderstanding",
    );
    if (!reason) return;
    try {
      await api(`/predictions/${result.id}/appeal`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      setAppealed(true);
    } catch (e) {
      alert(e.message);
    }
  };

  return (
    <div className="twoCol">
      <div className="panel composer">
        <div className="panelHead">
          <div>
            <span className="eyebrow">LIVE INFERENCE</span>
            <h2>Analyze a comment</h2>
          </div>
          <span className="modelBadge">
            {enableShield ? "BiLSTM + Shield XAI" : "BiLSTM · 6 labels"}
          </span>
        </div>

        <div className="sampleBar">
          <small>Quick test:</small>
          {QUICK_SAMPLES.map((s) => (
            <button
              type="button"
              key={s.label}
              className="sampleChip"
              onClick={() => setText(s.text)}
            >
              {s.label}
            </button>
          ))}
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength="10000"
          placeholder="Paste or type a comment in English, Hinglish, Hindi, Spanish, Arabic, or obfuscated text…"
        />

        <div className="shieldControls">
          <div className="controlCol">
            <label>Sensitivity profile</label>
            <select
              value={domainProfile}
              onChange={(e) => setDomainProfile(e.target.value)}
            >
              <option value="standard">Standard Moderation</option>
              <option value="classroom">Classroom / LMS (Strict)</option>
              <option value="community">News &amp; Community</option>
              <option value="gaming">Gaming &amp; Live Chat</option>
            </select>
          </div>
          <label className="shieldToggle">
            <input
              type="checkbox"
              checked={enableShield}
              onChange={(e) => setEnableShield(e.target.checked)}
            />
            <span>Anti-Evasion &amp; Multilingual Shield</span>
          </label>
          <button
            type="button"
            className="ghost contextToggle"
            onClick={() => setShowContext(!showContext)}
          >
            <MessageSquarePlus size={15} />
            {showContext ? "Hide parent context" : "Add parent context"}
          </button>
        </div>

        {showContext && (
          <div className="parentContextBox">
            <label>Parent comment (optional — detects reply escalation)</label>
            <textarea
              className="parentInput"
              value={parentText}
              onChange={(e) => setParentText(e.target.value)}
              maxLength="5000"
              placeholder="Paste the original comment being replied to…"
            />
          </div>
        )}

        <div className="composerBottom">
          <span>{text.length.toLocaleString()} / 10,000</span>
          <button
            className="ghost"
            onClick={() => {
              setText("");
              setParentText("");
            }}
          >
            Clear
          </button>
          <button
            className="primary"
            disabled={loading || !text.trim()}
            onClick={() => runAnalysis()}
          >
            {loading ? "Analyzing…" : "Run analysis"}
          </button>
        </div>
        <div className="threshold">
          <div>
            <b>Base decision threshold</b>
            <span>{Math.round(threshold * 100)}%</span>
          </div>
          <input
            type="range"
            min="0.05"
            max="0.95"
            step="0.05"
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
          />
          <small>Higher threshold = fewer labels marked as active.</small>
        </div>
      </div>
      <Result
        result={result}
        onApplyRewrite={applyRewrite}
        onAppeal={handleAppeal}
        appealed={appealed}
      />
    </div>
  );
}

function Result({ result, onApplyRewrite, onAppeal, appealed }) {
  if (!result)
    return (
      <div className="panel empty">
        <div className="emptyIcon">
          <ScanText />
        </div>
        <h3>Your analysis appears here</h3>
        <p>
          Enter a comment and run the model to see six probability scores,
          explainable word highlights, evasion detection, and a safe rewrite
          nudge.
        </p>
      </div>
    );
  const tokens = result.explainability?.tokens || [];
  const rewrite = result.rewriteSuggestion;
  const ctx = result.contextAnalysis;
  return (
    <div className="panel result">
      <div className="resultTop">
        <div>
          <span className="eyebrow">PREDICTION RESULT</span>
          <h2>
            {result.isToxic
              ? "Potentially harmful"
              : "No active toxicity detected"}
          </h2>
        </div>
        <span className={`risk ${result.riskLevel}`}>{result.riskLevel}</span>
      </div>

      <div className="metaPills">
        <span className="metaPill">
          <Languages size={13} /> {result.language || "en"}
        </span>
        {result.domainProfile && (
          <span className="metaPill">Profile: {result.domainProfile}</span>
        )}
        {result.evasionDetected && (
          <span className="metaPill warnPill">
            <ShieldAlert size={13} /> Evasion caught:{" "}
            {result.evasionTechniques?.join(", ").replaceAll("_", " ")}
          </span>
        )}
        {ctx?.hasParentContext && (
          <span className="metaPill">
            Context: {ctx.escalationStatus} (
            {ctx.escalationDelta >= 0 ? "+" : ""}
            {Math.round((ctx.escalationDelta || 0) * 100)}%)
          </span>
        )}
      </div>

      <div className="score">
        <div>
          <b>{Math.round(result.maxScore * 100)}%</b>
          <span>
            highest score (threshold {Math.round(result.threshold * 100)}%)
          </span>
        </div>
        <div className="meter">
          <i style={{ width: `${result.maxScore * 100}%` }}></i>
        </div>
      </div>

      {tokens.length > 0 && (
        <div className="xaiBox">
          <div className="xaiHead">
            <span className="eyebrow">EXPLAINABLE AI · WORD ATTRIBUTION</span>
            <small>{result.explainability?.summary}</small>
          </div>
          <div className="tokenHeatmap">
            {tokens.map((t, i) => (
              <span
                key={`${t.token}-${i}`}
                className={`xaiToken sev-${t.severity}`}
                title={
                  t.impact > 0
                    ? `${t.reason || "Impact"}: +${Math.round(t.impact * 100)}%`
                    : "Neutral token"
                }
              >
                {t.token}
                {t.impact >= 0.08 && <sub>{Math.round(t.impact * 100)}%</sub>}
              </span>
            ))}
          </div>
        </div>
      )}

      {ctx?.notes?.length > 0 && (
        <div className="ctxNotes">
          {ctx.notes.map((n, i) => (
            <small key={i}>{n}</small>
          ))}
        </div>
      )}

      <div className="labelList">
        {Object.entries(result.probabilities).map(([key, v]) => (
          <div className="labelRow" key={key}>
            <span>{labels[key]}</span>
            <div className="bar">
              <i
                className={v >= result.threshold ? "active" : ""}
                style={{ width: `${v * 100}%` }}
              ></i>
            </div>
            <b>{Math.round(v * 100)}%</b>
          </div>
        ))}
      </div>

      {rewrite && (
        <div className="rewriteBox">
          <div className="rewriteHead">
            <div>
              <span className="eyebrow">CONSTRUCTIVE DE-ESCALATION NUDGE</span>
              <b>
                Suggested safe rewrite ·{" "}
                <span className="dropBadge">
                  {Math.round(rewrite.originalScore * 100)}% →{" "}
                  {Math.round(rewrite.rewrittenScore * 100)}% (-
                  {rewrite.reductionPercent}%)
                </span>
              </b>
            </div>
            <Sparkles size={18} className="sparkIcon" />
          </div>
          <p className="rewritePreview">“{rewrite.suggestedText}”</p>
          <button
            type="button"
            className="primary rewriteBtn"
            onClick={() => onApplyRewrite(rewrite.suggestedText)}
          >
            Apply rewrite &amp; re-verify
          </button>
        </div>
      )}

      <div className="resultFooterRow">
        <div className="resultNote">
          <ShieldCheck size={17} />
          <span>
            Scores combine model probabilities with anti-evasion calibration.
            Disagree with this prediction?
          </span>
        </div>
        {result.id && (
          <button
            type="button"
            className="ghost appealBtn"
            disabled={appealed}
            onClick={onAppeal}
          >
            <Flag size={14} />
            {appealed ? "Sent to Review Queue" : "Report / Appeal"}
          </button>
        )}
      </div>
    </div>
  );
}

function HistoryPage() {
  const [rows, setRows] = useState([]);
  const load = () => {
    api("/predictions/history")
      .then(setRows)
      .catch(() => {});
  };
  useEffect(load, []);

  const appealRow = async (id) => {
    const reason = window.prompt(
      "Reason for flagging this prediction for human review:",
      "False positive or context nuance",
    );
    if (!reason) return;
    try {
      await api(`/predictions/${id}/appeal`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      load();
    } catch (e) {
      alert(e.message);
    }
  };

  return (
    <div className="panel">
      <div className="panelHead">
        <div>
          <span className="eyebrow">PERSONAL LOG</span>
          <h2>Prediction history</h2>
        </div>
        <span className="count">{rows.length} records</span>
      </div>
      {rows.length === 0 ? (
        <div className="empty small">
          <History />
          <h3>No predictions yet</h3>
          <p>Your analyzed comments will appear here.</p>
        </div>
      ) : (
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>Comment</th>
                <th>Language / Shield</th>
                <th>Risk</th>
                <th>Labels</th>
                <th>Score</th>
                <th>Review / Appeal</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r._id}>
                  <td className="commentCell">{r.text}</td>
                  <td>
                    <span className="tag">{r.language || "en"}</span>
                    {r.evasionDetected && (
                      <span className="tag warnTag">Evasion</span>
                    )}
                  </td>
                  <td>
                    <span className={`risk ${r.riskLevel}`}>{r.riskLevel}</span>
                  </td>
                  <td>
                    {r.labels?.length ? (
                      r.labels.map((x) => (
                        <span className="tag" key={x}>
                          {labels[x]}
                        </span>
                      ))
                    ) : (
                      <span className="muted">None</span>
                    )}
                  </td>
                  <td>{Math.round((r.maxScore || 0) * 100)}%</td>
                  <td>
                    {r.reviewStatus && r.reviewStatus !== "none" ? (
                      <span className={`tag status-${r.reviewStatus}`}>
                        {r.reviewStatus.replaceAll("_", " ")}
                      </span>
                    ) : (
                      <button
                        className="ghost miniBtn"
                        onClick={() => appealRow(r._id)}
                      >
                        <Flag size={12} /> Appeal
                      </button>
                    )}
                  </td>
                  <td>{new Date(r.createdAt).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const BENCHMARK_SAMPLE = [
  "You are a f*cking id10t",
  "y0u ar3 a b!tch",
  "Tu ek number ka chutiya hai",
  "Stop using hate speech, that is wrong.",
  "Great explanation, thanks for sharing!",
].join("\n");

function Research() {
  const [mode, setMode] = useState("batch");
  const [text, setText] = useState("");
  const [threshold, setThreshold] = useState(0.5);
  const [enableShield, setEnableShield] = useState(true);
  const [domainProfile, setDomainProfile] = useState("standard");
  const [out, setOut] = useState(null);
  const [bench, setBench] = useState(null);

  const run = async () => {
    const texts = text
      .split("\n")
      .map((x) => x.trim())
      .filter(Boolean);
    if (!texts.length) return;
    try {
      if (mode === "batch") {
        setOut(
          await api("/research/batch", {
            method: "POST",
            body: JSON.stringify({
              texts,
              threshold,
              enableShield,
              domainProfile,
            }),
          }),
        );
      } else {
        setBench(
          await api("/research/compare", {
            method: "POST",
            body: JSON.stringify({ texts, threshold, domainProfile }),
          }),
        );
      }
    } catch (e) {
      alert(e.message);
    }
  };
  return (
    <>
      <div className="researchIntro">
        <div>
          <span className="pill">RESEARCHER WORKSPACE</span>
          <h1>
            Experiment with <span>real inference.</span>
          </h1>
          <p>
            Run up to 500 comments in batch mode, or benchmark Legacy Raw BiLSTM
            against the LinguaShield Anti-Evasion &amp; Multilingual Shield
            side-by-side.
          </p>
        </div>
        <div className="researchIcon">
          <FlaskConical />
        </div>
      </div>
      <div className="twoCol">
        <div className="panel composer">
          <div className="panelHead">
            <div>
              <span className="eyebrow">
                {mode === "batch" ? "BATCH LAB" : "PIPELINE BENCHMARK"}
              </span>
              <h2>
                {mode === "batch"
                  ? "Batch comments"
                  : "Legacy vs. Shielded test"}
              </h2>
            </div>
            <div className="segTabs">
              <button
                className={mode === "batch" ? "segActive" : ""}
                onClick={() => setMode("batch")}
              >
                Batch
              </button>
              <button
                className={mode === "compare" ? "segActive" : ""}
                onClick={() => {
                  setMode("compare");
                  if (!text.trim()) setText(BENCHMARK_SAMPLE);
                }}
              >
                <Scale size={13} /> Benchmark
              </button>
            </div>
          </div>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="One comment per line…"
          />
          <div className="shieldControls">
            <div className="controlCol">
              <label>Domain profile</label>
              <select
                value={domainProfile}
                onChange={(e) => setDomainProfile(e.target.value)}
              >
                <option value="standard">Standard</option>
                <option value="classroom">Classroom / LMS</option>
                <option value="community">Community</option>
                <option value="gaming">Gaming</option>
              </select>
            </div>
            {mode === "batch" && (
              <label className="shieldToggle">
                <input
                  type="checkbox"
                  checked={enableShield}
                  onChange={(e) => setEnableShield(e.target.checked)}
                />
                <span>Enable Multilingual Shield</span>
              </label>
            )}
          </div>
          <div className="threshold">
            <div>
              <b>Threshold</b>
              <span>{Math.round(threshold * 100)}%</span>
            </div>
            <input
              type="range"
              min="0.05"
              max="0.95"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
          </div>
          <button className="primary" onClick={run}>
            {mode === "batch"
              ? "Run batch prediction"
              : "Compare Legacy vs. Shielded"}{" "}
            <FlaskConical size={17} />
          </button>
        </div>

        <div className="panel">
          <span className="eyebrow">
            {mode === "batch" ? "BATCH OUTPUT" : "BENCHMARK RESULTS"}
          </span>
          {mode === "batch" ? (
            !out ? (
              <div className="empty small">
                <FlaskConical />
                <h3>Waiting for a batch</h3>
                <p>Results and label frequencies will appear here.</p>
              </div>
            ) : (
              <>
                <div className="stats mini">
                  <Stat icon={ScanText} title="Comments" value={out.count} />
                  <Stat
                    icon={Activity}
                    title="Flagged"
                    value={out.results.filter((x) => x.isToxic).length}
                  />
                </div>
                <div className="labelList">
                  {out.results.slice(0, 20).map((r, i) => (
                    <div className="batchRow" key={i}>
                      <span>
                        {i + 1}. {r.text}
                      </span>
                      <b>
                        {r.language} · {Math.round(r.maxScore * 100)}%
                      </b>
                    </div>
                  ))}
                </div>
              </>
            )
          ) : !bench ? (
            <div className="empty small">
              <Scale />
              <h3>Ready to benchmark</h3>
              <p>
                Compare raw English BiLSTM against LinguaShield on obfuscated,
                multilingual, and code-mixed comments.
              </p>
            </div>
          ) : (
            <>
              <div className="stats mini">
                <Stat
                  icon={ShieldAlert}
                  title="Caught only by Shield"
                  value={bench.caughtByShield}
                />
                <Stat
                  icon={Activity}
                  title="Evasions detected"
                  value={bench.evasionCount}
                />
              </div>
              <div className="compareList">
                {bench.comparisons.map((c, i) => (
                  <div className="compareRow" key={i}>
                    <div className="compareText">
                      <span>{c.text}</span>
                      <small className="muted">
                        {c.language}
                        {c.evasionDetected ? " · Evasion normalized" : ""}
                      </small>
                    </div>
                    <div className="compareScores">
                      <span className="tag">
                        Legacy: {Math.round(c.legacy.maxScore * 100)}%{" "}
                        {c.legacy.isToxic ? "(Toxic)" : "(Safe)"}
                      </span>
                      <span
                        className={`tag ${c.shielded.isToxic ? "dangerTag" : "safeTag"}`}
                      >
                        Shielded: {Math.round(c.shielded.maxScore * 100)}%{" "}
                        {c.shielded.isToxic ? "(Toxic)" : "(Safe)"}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}

function UsersPage() {
  const [users, setUsers] = useState([]);
  const load = () =>
    api("/admin/users")
      .then(setUsers)
      .catch((e) => alert(e.message));
  useEffect(load, []);
  const change = async (id, role) => {
    await api(`/admin/users/${id}/role`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    });
    load();
  };
  const status = async (id, active) => {
    await api(`/admin/users/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ active }),
    });
    load();
  };
  return (
    <div className="panel">
      <div className="panelHead">
        <div>
          <span className="eyebrow">ADMINISTRATION</span>
          <h2>User &amp; role management</h2>
        </div>
        <span className="count">{users.length} users</span>
      </div>
      <div className="tableWrap">
        <table>
          <thead>
            <tr>
              <th>User</th>
              <th>Role</th>
              <th>Status</th>
              <th>Last login</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u._id}>
                <td>
                  <b>{u.name}</b>
                  <br />
                  <small className="muted">{u.email}</small>
                </td>
                <td>
                  <select
                    value={u.role}
                    onChange={(e) => change(u._id, e.target.value)}
                  >
                    <option>user</option>
                    <option>researcher</option>
                    <option>admin</option>
                  </select>
                </td>
                <td>
                  <span className={u.active ? "online" : "offline"}>
                    {u.active ? "Active" : "Disabled"}
                  </span>
                </td>
                <td>
                  {u.lastLogin
                    ? new Date(u.lastLogin).toLocaleString()
                    : "Never"}
                </td>
                <td>
                  <button
                    className="ghost"
                    onClick={() => status(u._id, !u.active)}
                  >
                    {u.active ? "Disable" : "Enable"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
