import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Layers,
  ListChecks,
  LoaderCircle,
  Play,
  Sparkles,
} from "lucide-react";
import api from "../services/api";

function LectureDetails({ lecture, onBack, onOpenFlashcards, onOpenQuizzes }) {
  const [loadedDetails, setLoadedDetails] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    if (!lecture?.id || (lecture.summary && lecture.extracted_text !== undefined)) return;

    api.get(`/api/lectures/${lecture.id}`)
      .then((response) => setLoadedDetails(response.data))
      .catch((requestError) => {
        setLoadError({
          id: lecture.id,
          message: requestError.response?.data?.detail ||
            "Could not load this lecture.",
        });
      });
  }, [lecture?.id, lecture?.summary, lecture?.extracted_text]);

  const details = loadedDetails?.id === lecture?.id
    ? { ...lecture, ...loadedDetails }
    : lecture;
  const loading = Boolean(
    lecture?.id &&
    (!lecture.summary || lecture.extracted_text === undefined) &&
    loadedDetails?.id !== lecture.id &&
    loadError?.id !== lecture.id
  );
  const error = loadError?.id === lecture?.id ? loadError.message : "";
  const transcriptLines = (
    details?.source_type === "youtube" && details.extracted_text
      ? details.extracted_text.split(/\r?\n/).map((line, index) => {
        const match = line.match(/^\[(\d{2}):(\d{2})\]\s*(.*)$/);
        if (!match) return { id: index, text: line, seconds: null };
        return {
          id: index,
          text: match[3],
          seconds: Number(match[1]) * 60 + Number(match[2]),
          time: `${match[1]}:${match[2]}`,
        };
      }).filter((line) => line.text.trim())
      : []
  );

  const transcriptUrl = (seconds) => {
    if (!details?.source_url || seconds === null) return null;
    try {
      const url = new URL(details.source_url);
      url.searchParams.set("t", `${seconds}s`);
      return url.toString();
    } catch {
      return null;
    }
  };

  if (!details) {
    return (
      <section className="feature-view empty-state">
        <h2>No lecture selected</h2>
        <button className="primary-button" onClick={onBack}>
          <ArrowLeft size={17} /> Back to lectures
        </button>
      </section>
    );
  }

  return (
    <section className="feature-view">
      <button className="text-button" onClick={onBack}>
        <ArrowLeft size={17} /> Back to lectures
      </button>
      <div className="results-heading">
        <div>
          <span className="hero-tag"><Sparkles size={15} /> STUDY MATERIAL</span>
          <h2>{details.title}</h2>
          <p>
            {details.source_type === "youtube" ? "YouTube transcript" : `${details.pages} pages`}
            {" · "}{details.filename}
          </p>
        </div>
        <span className="lecture-ready-label"><CheckCircle2 size={16} /> Materials ready</span>
      </div>

      {error && <p className="result-error" role="alert">{error}</p>}
      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Loading saved study materials...</p>
        </div>
      )}
      {!loading && details.summary ? (
        <>
          <nav className="lecture-tabs" aria-label="Lecture sections">
            {[
              ["overview", "Overview"],
              ["summary", "Summary"],
              ["notes", "Detailed notes"],
              ...(details.source_type === "youtube" ? [["transcript", "Transcript"]] : []),
            ].map(([id, label]) => (
              <button
                className={`lecture-tab${activeTab === id ? " active" : ""}`}
                key={id}
                onClick={() => setActiveTab(id)}
                aria-selected={activeTab === id}
                role="tab"
              >
                {label}
              </button>
            ))}
          </nav>

          {activeTab === "overview" && (
            <div className="lecture-overview-grid">
              <article className="result-panel lecture-overview-summary">
                <h3><Sparkles size={18} /> At a glance</h3>
                <p>{details.summary}</p>
              </article>
              <article className="result-panel lecture-source-panel">
                <h3><BookOpen size={18} /> Lecture details</h3>
                <dl>
                  <div><dt>Source</dt><dd>{details.source_type === "youtube" ? "YouTube captions" : "PDF document"}</dd></div>
                  <div><dt>File or video</dt><dd>{details.filename}</dd></div>
                  <div><dt>Material status</dt><dd>Summary and notes are saved</dd></div>
                </dl>
                {details.source_url && (
                  <a className="source-link" href={details.source_url} target="_blank" rel="noreferrer">
                    <Play size={15} /> Open original video
                  </a>
                )}
              </article>
            </div>
          )}
          {activeTab === "summary" && (
            <article className="result-panel lecture-reading-panel">
              <h3><Sparkles size={18} /> Lecture summary</h3>
              <p>{details.summary}</p>
            </article>
          )}
          {activeTab === "notes" && (
            <article className="result-panel lecture-reading-panel">
              <h3><Layers size={18} /> Detailed notes</h3>
              <div className="generated-notes">{details.detailed_notes}</div>
            </article>
          )}
          {activeTab === "transcript" && details.source_type === "youtube" && (
            <article className="result-panel lecture-reading-panel transcript-panel">
              <h3><Play size={18} /> Timestamped transcript</h3>
              {transcriptLines.length ? (
                <div className="transcript-list">
                  {transcriptLines.map((line) => {
                    const url = transcriptUrl(line.seconds);
                    return (
                      <div className="transcript-line" key={line.id}>
                        {url ? (
                          <a href={url} target="_blank" rel="noreferrer">{line.time}</a>
                        ) : (
                          <span>{line.time || "Transcript"}</span>
                        )}
                        <p>{line.text}</p>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p>The saved transcript has no timestamped lines.</p>
              )}
            </article>
          )}
        </>
      ) : (
        !loading && <div className="empty-state"><p>Study materials are not available.</p></div>
      )}

      <div className="section-actions">
        <button className="primary-button" onClick={onOpenFlashcards}>
          <Layers size={17} /> Review flashcards
        </button>
        <button className="secondary-button" onClick={onOpenQuizzes}>
          <ListChecks size={17} /> Practice a quiz
        </button>
      </div>
    </section>
  );
}

export default LectureDetails;
