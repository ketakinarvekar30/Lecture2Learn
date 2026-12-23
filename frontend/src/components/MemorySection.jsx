import { useEffect, useState } from "react";
import {
  ArrowRight,
  Brain,
  Check,
  LoaderCircle,
  Settings2,
  Trash2,
} from "lucide-react";
import api from "../services/api";

const categoryLabels = {
  learning_preference: "Learning preference",
  weak_concept: "Weak concept",
  repeated_misconception: "Repeated misconception",
  strong_concept: "Strong concept",
  learning_goal: "Learning goal",
  progress_update: "Progress update",
};

function formatDate(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : date.toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
}

function MemorySection({ onOpenSettings }) {
  const [memories, setMemories] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadMemories = () => api.get("/api/memory").then((response) => {
    setMemories(response.data);
    setSelectedIds((current) => current.filter(
      (id) => response.data.some((memory) => memory.id === id),
    ));
  });

  useEffect(() => {
    loadMemories()
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load saved learning memory.",
        );
      })
      .finally(() => setLoading(false));
  }, []);

  const counts = memories.reduce((result, memory) => {
    result[memory.category || memory.type] = (
      result[memory.category || memory.type] || 0
    ) + 1;
    return result;
  }, {});

  const deleteMemory = async (id) => {
    setError("");
    setNotice("");
    try {
      await api.delete(`/api/memory/${id}`);
      await loadMemories();
      setNotice("Learning memory deleted.");
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not delete this learning memory.",
      );
    }
  };

  const deleteSelected = async () => {
    if (!selectedIds.length || deleting) return;
    const confirmed = window.confirm(
      `Delete ${selectedIds.length} selected learning ${selectedIds.length === 1 ? "memory" : "memories"}? This cannot be undone.`,
    );
    if (!confirmed) return;

    setDeleting(true);
    setError("");
    setNotice("");
    try {
      for (const id of selectedIds) {
        await api.delete(`/api/memory/${id}`);
      }
      setSelectedIds([]);
      await loadMemories();
      setNotice("Selected learning memories deleted.");
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Some selected memories could not be deleted. Your list has been refreshed.",
      );
      await loadMemories();
    } finally {
      setDeleting(false);
    }
  };

  const toggleMemory = (id) => {
    setSelectedIds((current) => (
      current.includes(id)
        ? current.filter((selectedId) => selectedId !== id)
        : [...current, id]
    ));
  };

  const selectAll = () => {
    setSelectedIds((current) => (
      current.length === memories.length ? [] : memories.map((memory) => memory.id)
    ));
  };

  return (
    <section className="feature-view memory-page">
      <div className="section-heading memory-page-heading">
        <div>
          <span className="eyebrow">YOUR PERSONAL LEARNING PROFILE</span>
          <h2>My learning memory</h2>
          <p>Review the preferences and learning patterns saved from your activity.</p>
        </div>
        <button className="secondary-button" onClick={onOpenSettings}>
          <Settings2 size={17} /> Edit preferences
        </button>
      </div>
      {error && <p className="result-error" role="alert">{error}</p>}
      {notice && <p className="success-message" role="status">{notice}</p>}

      <section className="memory-intro-panel">
        <div className="memory-intro-icon"><Brain size={25} /></div>
        <div>
          <span className="eyebrow">WHAT LECTURE2LEARN HAS LEARNED ABOUT YOU</span>
          <p>
            Your profile is built from preferences you save and submitted quiz answers.
            Relevant memories can guide future explanations and revision suggestions.
            They do not replace lecture material as the source of facts.
          </p>
        </div>
      </section>

      <div className="memory-category-grid" aria-label="Memory category counts">
        {[
          ["learning_preference", "Preferences", "memory-count-lilac"],
          ["weak_concept", "Needs practice", "memory-count-coral"],
          ["repeated_misconception", "Misconceptions", "memory-count-peach"],
          ["strong_concept", "Strengths", "memory-count-mint"],
        ].map(([category, label, color]) => (
          <article className={`memory-count-card ${color}`} key={category}>
            <strong>{counts[category] || 0}</strong>
            <span>{label}</span>
          </article>
        ))}
      </div>

      <div className="memory-list-heading">
        <div>
          <h3>Saved learning facts</h3>
          <p>{loading ? "Loading your learning profile..." : `${memories.length} saved ${memories.length === 1 ? "memory" : "memories"}`}</p>
        </div>
        {memories.length > 0 && (
          <div className="memory-list-actions">
            <button className="text-button" onClick={selectAll}>
              {selectedIds.length === memories.length ? "Clear selection" : "Select all"}
            </button>
            <button
              className="secondary-button danger-button"
              onClick={deleteSelected}
              disabled={!selectedIds.length || deleting}
            >
              {deleting
                ? <LoaderCircle className="spin" size={16} />
                : <Trash2 size={16} />}
              Delete selected{selectedIds.length ? ` (${selectedIds.length})` : ""}
            </button>
          </div>
        )}
      </div>

      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Loading saved memory...</p>
        </div>
      )}
      {!loading && memories.length === 0 && (
        <div className="empty-state">
          <Brain size={29} />
          <h3>Your learning profile is just getting started</h3>
          <p>Save a learning preference or submit a quiz to begin building memory from your own activity.</p>
          <button className="primary-button" onClick={onOpenSettings}>
            Set learning preferences <ArrowRight size={16} />
          </button>
        </div>
      )}
      {!loading && memories.length > 0 && (
        <div className="memory-card-grid">
          {memories.map((memory) => {
            const category = memory.category || memory.type;
            return (
              <article
                className={`memory-card memory-${category}`}
                key={memory.id}
              >
                <div className="memory-card-heading">
                  <label className="memory-select">
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(memory.id)}
                      onChange={() => toggleMemory(memory.id)}
                      aria-label={`Select ${categoryLabels[category] || category} memory`}
                    />
                    <span><Check size={12} /></span>
                  </label>
                  <span className="memory-category-chip">
                    {categoryLabels[category] || category.replaceAll("_", " ")}
                  </span>
                  <button
                    className="icon-button"
                    onClick={() => deleteMemory(memory.id)}
                    aria-label={`Delete ${categoryLabels[category] || category} memory`}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
                <p className="memory-content-text">{memory.content}</p>
                <div className="memory-evidence">
                  <strong>Why it was remembered</strong>
                  <p>{memory.reason || "Reason not available for this older memory."}</p>
                </div>
                <div className="memory-card-footer">
                  <span>
                    Source: {memory.source_type === "user"
                      ? "You"
                      : memory.source_type === "quiz_attempt"
                        ? `Quiz attempt #${memory.source_id}`
                        : memory.source_type || "Learning activity"}
                  </span>
                  <span>{Math.round((memory.confidence || 0) * 100)}% confidence</span>
                  <small>Created {formatDate(memory.created_at)} · Updated {formatDate(memory.updated_at)}</small>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export default MemorySection;
