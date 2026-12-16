import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { api, apiDownload } from "../lib/api.js";

const ALL_LABELS = [
  "toxic",
  "severe_toxic",
  "obscene",
  "threat",
  "insult",
  "identity_hate",
];

const LABEL_NAMES = {
  toxic: "Toxic",
  severe_toxic: "Severe Toxic",
  obscene: "Obscene",
  threat: "Threat",
  insult: "Insult",
  identity_hate: "Identity Hate",
};

export default function ReviewQueue() {
  const [filter, setFilter] = useState("open");
  const [data, setData] = useState({ items: [], summary: {} });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notes, setNotes] = useState({});
  const [selectedLabels, setSelectedLabels] = useState({});
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api(`/review/queue?status=${filter}`);
      setData(res);
      const initialLabels = {};
      for (const item of res.items || []) {
        initialLabels[item._id] = item.correctedLabels?.length
          ? item.correctedLabels
          : item.labels || [];
      }
      setSelectedLabels(initialLabels);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleLabel = (id, lbl) => {
    setSelectedLabels((prev) => {
      const current = prev[id] || [];
      const next = current.includes(lbl)
        ? current.filter((x) => x !== lbl)
        : [...current, lbl];
      return { ...prev, [id]: next };
    });
  };

  const resolve = async (id, decision) => {
    setBusyId(id);
    try {
      await api(`/review/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          decision,
          correctedLabels: selectedLabels[id] || [],
          note: notes[id] || "",
        }),
      });
      await load();
    } catch (e) {
      alert(e.message);
    } finally {
      setBusyId(null);
    }
  };

  const exportData = async (format) => {
    try {
      await apiDownload(
        `/review/export?format=${format}`,
        `voxora_active_learning_dataset.${format}`,
      );
    } catch (e) {
      alert(e.message);
    }
  };

  const s = data.summary || {};

  return (
    <div className="insightsPage">
      <div className="insightsIntro">
        <div>
          <span className="pill">HUMAN-IN-THE-LOOP ACTIVE LEARNING</span>
          <h1>
            Moderator <span>review queue.</span>
          </h1>
          <p>
            Audit uncertain predictions, resolve user appeals, fix false
            positives/negatives, and export human-verified ground truth for
            retraining.
          </p>
        </div>
        <div className="reviewExportGroup">
          <button
            className="ghost refreshInsights"
            onClick={() => exportData("csv")}
          >
            <Download size={15} /> Export CSV
          </button>
          <button
            className="ghost refreshInsights"
            onClick={() => exportData("jsonl")}
          >
            <Download size={15} /> Export JSONL
          </button>
          <button
            className="ghost refreshInsights"
            onClick={load}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? "spinning" : ""} /> Refresh
          </button>
        </div>
      </div>

      <div className="stats">
        <div className="stat">
          <AlertTriangle size={19} />
          <small>Pending review</small>
          <strong>{s.pendingCount ?? 0}</strong>
          <span>Uncertain band (35–65%)</span>
        </div>
        <div className="stat">
          <ShieldAlert size={19} />
          <small>User appeals</small>
          <strong>{s.appealedCount ?? 0}</strong>
          <span>Disputed predictions</span>
        </div>
        <div className="stat">
          <XCircle size={19} />
          <small>False positives</small>
          <strong>{s.falsePositiveCount ?? 0}</strong>
          <span>Overridden as safe</span>
        </div>
        <div className="stat">
          <CheckCircle2 size={19} />
          <small>Verified precision</small>
          <strong>
            {s.precisionEstimate !== null && s.precisionEstimate !== undefined
              ? `${s.precisionEstimate}%`
              : "—"}
          </strong>
          <span>From {s.verifiedCount ?? 0} confirmed toxic</span>
        </div>
      </div>

      <div className="panel">
        <div className="panelHead">
          <div>
            <span className="eyebrow">TRIAGE QUEUE</span>
            <h2>Moderation &amp; calibration decisions</h2>
          </div>
          <div className="segTabs">
            {[
              ["open", "Open Queue"],
              ["appealed", "Appeals"],
              ["resolved", "Resolved"],
              ["all", "All"],
            ].map(([val, label]) => (
              <button
                key={val}
                className={filter === val ? "segActive" : ""}
                onClick={() => setFilter(val)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {error && <div className="error">{error}</div>}

        {loading && !data.items?.length ? (
          <div className="empty small">
            <p>Loading review queue…</p>
          </div>
        ) : !data.items?.length ? (
          <div className="empty small">
            <CheckCircle2 />
            <h3>Queue is clear</h3>
            <p>
              No predictions match this filter. Borderline comments (35–65%
              confidence) and user appeals appear here automatically.
            </p>
          </div>
        ) : (
          <div className="reviewList">
            {data.items.map((item) => (
              <div className="reviewCard" key={item._id}>
                <div className="reviewCardTop">
                  <div className="reviewBadges">
                    <span className={`risk ${item.riskLevel}`}>
                      {item.riskLevel} · {Math.round((item.maxScore || 0) * 100)}%
                    </span>
                    <span className="tag">{item.language || "en"}</span>
                    {item.domainProfile && (
                      <span className="tag">{item.domainProfile}</span>
                    )}
                    {item.evasionDetected && (
                      <span className="tag warnTag">Evasion Normalized</span>
                    )}
                    <span className={`tag status-${item.reviewStatus}`}>
                      {item.reviewStatus?.replaceAll("_", " ")}
                    </span>
                  </div>
                  <small className="muted">
                    {new Date(item.createdAt).toLocaleString()}
                  </small>
                </div>

                <p className="reviewText">{item.text}</p>

                {item.appealReason && (
                  <div className="appealNote">
                    <b>User appeal:</b> {item.appealReason}
                  </div>
                )}

                {item.explainability?.summary && (
                  <div className="muted smallNote">
                    {item.explainability.summary}
                  </div>
                )}

                <div className="reviewLabelPicker">
                  <small>Ground-truth labels:</small>
                  <div className="chipPicker">
                    {ALL_LABELS.map((lbl) => {
                      const active = (selectedLabels[item._id] || []).includes(
                        lbl,
                      );
                      return (
                        <button
                          type="button"
                          key={lbl}
                          className={`chipBtn ${active ? "on" : ""}`}
                          onClick={() => toggleLabel(item._id, lbl)}
                        >
                          {LABEL_NAMES[lbl]}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="reviewActions">
                  <input
                    className="reviewNoteInput"
                    placeholder="Optional moderator note…"
                    value={notes[item._id] ?? item.reviewNote ?? ""}
                    onChange={(e) =>
                      setNotes({ ...notes, [item._id]: e.target.value })
                    }
                  />
                  <button
                    className="btnSafe"
                    disabled={busyId === item._id}
                    onClick={() => resolve(item._id, "false_positive")}
                  >
                    Mark Safe (False Positive)
                  </button>
                  <button
                    className="btnWarn"
                    disabled={busyId === item._id}
                    onClick={() => resolve(item._id, "false_negative")}
                  >
                    Missed Toxic (FN)
                  </button>
                  <button
                    className="btnDanger"
                    disabled={busyId === item._id}
                    onClick={() => resolve(item._id, "verified_toxic")}
                  >
                    Confirm Toxic
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
