import { useEffect, useState } from "react";
import {
  Brain,
  Check,
  LoaderCircle,
  Palette,
  Save,
  UserRound,
} from "lucide-react";
import api from "../services/api";

const preferenceFields = [
  ["explanation_style", "Explanation style", "For example, step by step"],
  ["preferred_language", "Preferred language", "For example, English"],
  ["learning_goal", "Learning goal", "What would you like to learn or achieve?"],
];

function readValue(memory) {
  const separator = memory.content.indexOf(":");
  return separator < 0 ? memory.content : memory.content.slice(separator + 1).trim();
}

function SettingsSection({ theme, onThemeChange, onOpenMemory }) {
  const [values, setValues] = useState({
    explanation_style: "",
    preferred_language: "",
    learning_goal: "",
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadPreferences = () => api.get("/api/memory").then((response) => {
    const nextValues = {
      explanation_style: "",
      preferred_language: "",
      learning_goal: "",
    };
    response.data.forEach((memory) => {
      const match = memory.memory_key?.match(/^preference:(.+)$/);
      if (match && Object.hasOwn(nextValues, match[1])) {
        nextValues[match[1]] = readValue(memory);
      }
    });
    setValues(nextValues);
  });

  useEffect(() => {
    loadPreferences()
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load your learning preferences.",
        );
      })
      .finally(() => setLoading(false));
  }, []);

  const savePreferences = async (event) => {
    event.preventDefault();
    const preferences = Object.fromEntries(
      Object.entries(values)
        .filter(([, value]) => value.trim())
        .map(([key, value]) => [key, value.trim()]),
    );
    if (!Object.keys(preferences).length) {
      setError("Enter at least one learning preference or goal.");
      return;
    }

    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.put("/api/memory/preferences", preferences);
      await loadPreferences();
      setNotice("Your learning preferences have been saved.");
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not save your learning preferences.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="feature-view settings-page">
      <div className="section-heading">
        <div>
          <span className="eyebrow">MAKE YOUR SPACE YOURS</span>
          <h2>Settings</h2>
          <p>Control your learning preferences and the look of this workspace.</p>
        </div>
      </div>
      {error && <p className="result-error" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}

      <div className="settings-grid">
        <article className="result-panel settings-profile-card">
          <div className="settings-card-heading">
            <span className="settings-icon profile-settings-icon"><UserRound size={20} /></span>
            <div>
              <h3>Student profile</h3>
              <p>Your local learning workspace</p>
            </div>
          </div>
          <dl className="settings-profile-details">
            <div><dt>Profile</dt><dd>Local learner</dd></div>
            <div><dt>Data storage</dt><dd>This app's configured database</dd></div>
            <div><dt>Sign-in</dt><dd>Not configured</dd></div>
          </dl>
          <button className="text-button" onClick={onOpenMemory}>
            View learning memory <Brain size={16} />
          </button>
        </article>

        <article className="result-panel theme-settings-card">
          <div className="settings-card-heading">
            <span className="settings-icon theme-settings-icon"><Palette size={20} /></span>
            <div>
              <h3>Theme preference</h3>
              <p>Saved in this browser</p>
            </div>
          </div>
          <label className="settings-field">
            Color theme
            <select value={theme} onChange={(event) => onThemeChange(event.target.value)}>
              <option value="pastel">Pastel clay</option>
              <option value="sunshine">Warm pastel</option>
            </select>
          </label>
          <div className="theme-preview" aria-hidden="true">
            <span className="theme-swatch theme-swatch-blue" />
            <span className="theme-swatch theme-swatch-mint" />
            <span className="theme-swatch theme-swatch-peach" />
            <span className="theme-swatch theme-swatch-lilac" />
          </div>
        </article>

        <form className="result-panel settings-preferences" onSubmit={savePreferences}>
          <div className="settings-card-heading">
            <span className="settings-icon preferences-settings-icon"><Brain size={20} /></span>
            <div>
              <h3>Learning preferences</h3>
              <p>Used to tailor future explanations and study materials.</p>
            </div>
          </div>
          {loading ? (
            <div className="settings-loading"><LoaderCircle className="spin" /> Loading preferences...</div>
          ) : (
            <>
              <div className="settings-fields">
                {preferenceFields.map(([key, label, placeholder]) => (
                  <label className="settings-field" key={key}>
                    {label}
                    <input
                      value={values[key]}
                      onChange={(event) => setValues((current) => ({
                        ...current,
                        [key]: event.target.value,
                      }))}
                      placeholder={placeholder}
                      maxLength={key === "learning_goal" ? 200 : 100}
                    />
                  </label>
                ))}
              </div>
              <button className="primary-button" disabled={saving}>
                {saving ? <LoaderCircle className="spin" size={16} /> : <Save size={16} />}
                Save learning preferences
              </button>
            </>
          )}
        </form>
      </div>

      <p className="settings-footnote">
        <Check size={15} /> Learning preferences are stored as learning memories. Theme choice stays on this device.
      </p>
    </section>
  );
}

export default SettingsSection;
