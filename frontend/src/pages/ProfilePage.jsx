import { useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Lock,
  Mail,
  MapPin,
  Phone,
  Save,
  Shield,
  User as UserIcon,
} from "lucide-react";
import { api, saveAuth, token } from "../lib/api.js";

export default function ProfilePage({ user, onUpdateUser }) {
  const [form, setForm] = useState({
    name: user?.name || "",
    email: user?.email || "",
    mobile: user?.mobile || "",
    address: user?.address || "",
    bio: user?.bio || "",
    avatar: user?.avatar || "",
    role: user?.role || "user",
  });
  const [meta, setMeta] = useState({
    active: user?.active ?? true,
    createdAt: user?.createdAt || null,
    lastLogin: user?.lastLogin || null,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    let mounted = true;
    api("/auth/me")
      .then((d) => {
        if (!mounted || !d?.user) return;
        const u = d.user;
        setForm({
          name: u.name || "",
          email: u.email || "",
          mobile: u.mobile || "",
          address: u.address || "",
          bio: u.bio || "",
          avatar: u.avatar || "",
          role: u.role || "user",
        });
        setMeta({
          active: u.active ?? true,
          createdAt: u.createdAt || null,
          lastLogin: u.lastLogin || null,
        });
        saveAuth(token(), u);
        onUpdateUser(u);
      })
      .catch(() => {})
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const handleAvatarUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 250 * 1024) {
      setError("Please choose an image under 250 KB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setError("");
      setForm((prev) => ({ ...prev, avatar: String(reader.result || "") }));
    };
    reader.readAsDataURL(file);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError("");
    setSavedMsg("");
    setSaving(true);
    try {
      const d = await api("/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({
          name: form.name,
          mobile: form.mobile,
          address: form.address,
          bio: form.bio,
          avatar: form.avatar,
          role: form.role,
        }),
      });
      saveAuth(d.token, d.user);
      onUpdateUser(d.user);
      setSavedMsg(d.message || "Profile updated successfully.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="profilePage">
      <div className="panel profileHeroCard">
        <div className="profileIdentity">
          <div className="profileAvatarLarge">
            {form.avatar ? (
              <img src={form.avatar} alt={form.name || "Profile"} />
            ) : (
              <span>{(form.name || form.role || "U")[0].toUpperCase()}</span>
            )}
          </div>
          <div className="profileSummary">
            <span className="eyebrow">USER PROFILE SECTION</span>
            <h2>{form.name || "Unnamed User"}</h2>
            <p className="muted">
              {form.bio ||
                "Add a short profile summary, role details, and contact information below."}
            </p>
            <div className="metaPills">
              <span className="metaPill">
                <Shield size={13} /> Role: <b>{form.role}</b>
              </span>
              <span className="metaPill">
                Status: {meta.active ? "Active" : "Disabled"}
              </span>
              {meta.createdAt && (
                <span className="metaPill">
                  Joined {new Date(meta.createdAt).toLocaleDateString()}
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="avatarControls">
          <label className="ghost avatarUploadBtn">
            <Camera size={15} /> Upload photo
            <input
              type="file"
              accept="image/*"
              hidden
              onChange={handleAvatarUpload}
            />
          </label>
          {form.avatar && (
            <button
              type="button"
              className="ghost"
              onClick={() => setForm({ ...form, avatar: "" })}
            >
              Remove photo
            </button>
          )}
        </div>
      </div>

      <form className="panel profileFormCard" onSubmit={handleSave}>
        <div className="panelHead">
          <div>
            <span className="eyebrow">ACCOUNT DETAILS</span>
            <h2>Edit profile information</h2>
          </div>
          <span className="count">Email locked · Other fields editable</span>
        </div>

        {loading && <p className="muted">Refreshing latest profile…</p>}
        {error && <div className="error">{error}</div>}
        {savedMsg && (
          <div className="authSuccess profileSaved">
            <CheckCircle2 size={16} />
            <span>{savedMsg}</span>
          </div>
        )}

        <div className="profileGrid">
          <label className="fieldBox">
            <span>
              <UserIcon size={14} /> User Name
            </span>
            <input
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="Enter your full name"
              maxLength={120}
              required
            />
          </label>

          <label className="fieldBox lockedField">
            <span>
              <Mail size={14} /> Email Address
              <em className="lockTag">
                <Lock size={11} /> Not editable
              </em>
            </span>
            <input type="email" value={form.email} disabled readOnly />
          </label>

          <label className="fieldBox">
            <span>
              <Phone size={14} /> Mobile Number
            </span>
            <input
              type="tel"
              value={form.mobile}
              onChange={(e) => setForm({ ...form, mobile: e.target.value })}
              placeholder="e.g. +91 98765 43210"
              maxLength={30}
            />
          </label>

          <label className="fieldBox">
            <span>
              <Shield size={14} /> Role
            </span>
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
            >
              <option value="user">User</option>
              <option value="researcher">Researcher</option>
              <option value="admin">Admin</option>
            </select>
          </label>

          <label className="fieldBox fullWidth">
            <span>
              <MapPin size={14} /> Address
            </span>
            <input
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
              placeholder="Street, City, State, Postal Code"
              maxLength={300}
            />
          </label>

          <label className="fieldBox fullWidth">
            <span>
              <UserIcon size={14} /> User Profile / Bio
            </span>
            <textarea
              rows={3}
              value={form.bio}
              onChange={(e) => setForm({ ...form, bio: e.target.value })}
              placeholder="Describe your moderation role, research focus, or profile summary…"
              maxLength={500}
            />
          </label>
        </div>

        <div className="profileFormActions">
          <button type="submit" className="primary" disabled={saving}>
            <Save size={16} />
            {saving ? "Saving changes…" : "Save profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
