import { useEffect, useState } from "react";
import { Clock3, LoaderCircle, Play } from "lucide-react";
import api from "../services/api";

function YouTubeSection({ onProcessed }) {
  const [url, setUrl] = useState("");
  const [recentLectures, setRecentLectures] = useState([]);
  const [recentLoading, setRecentLoading] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/lectures/")
      .then((response) => {
        setRecentLectures(
          response.data.filter((lecture) => lecture.source_type === "youtube"),
        );
      })
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load recent YouTube lectures.",
        );
      })
      .finally(() => setRecentLoading(false));
  }, []);

  const processVideo = async (event) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await api.post("/api/youtube/process", { url });
      onProcessed(response.data);
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not process this YouTube transcript."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="feature-view">
      <div className="section-heading">
        <div>
          <span className="eyebrow">TRANSCRIPT-BASED STUDY</span>
          <h2>Learn from YouTube</h2>
          <p>Turn available captions into a summary, notes, flashcards and quizzes.</p>
        </div>
      </div>
      <div className="youtube-page-grid">
        <form className="result-panel youtube-form" onSubmit={processVideo}>
          <div className="youtube-form-illustration"><Play size={30} /></div>
          <h3>Process a lecture transcript</h3>
          <p>Paste a public YouTube link. Lecture2Learn uses captions when available; it does not analyze the video itself.</p>
          <label htmlFor="youtube-url">YouTube video URL</label>
          <input
            id="youtube-url"
            type="url"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://www.youtube.com/watch?v=..."
            required
          />
          <p className="youtube-language-note">Caption language preferences are used when available; English captions are preferred otherwise.</p>
          <button className="primary-button" disabled={loading || !url.trim()}>
            {loading ? <LoaderCircle className="spin" size={17} /> : <Play size={17} />}
            {loading ? "Processing captions..." : "Process lecture"}
          </button>
        </form>
        <aside className="result-panel youtube-explainer">
          <span className="youtube-explainer-icon"><Clock3 size={20} /></span>
          <h3>What happens next?</h3>
          <ol>
            <li>Available captions are retrieved with timestamps.</li>
            <li>Study notes are generated from the transcript.</li>
            <li>Open the saved lecture to follow timestamp links.</li>
          </ol>
          <p>If captions are unavailable, the app will explain why processing could not continue.</p>
        </aside>
      </div>
      {error && <p className="result-error" role="alert">{error}</p>}
      <section className="youtube-recent-section">
        <div className="feature-subheading">
          <div><h3>Recently processed</h3><span>Saved caption-based lectures</span></div>
        </div>
        {recentLoading ? (
          <div className="empty-state"><LoaderCircle className="spin" /><p>Loading saved transcripts...</p></div>
        ) : recentLectures.length ? (
          <div className="recent-lecture-list">
            {recentLectures.map((lecture) => (
              <button
                className="recent-lecture"
                key={lecture.id}
                onClick={() => onProcessed(lecture)}
              >
                <span className="recent-lecture-icon lecture-youtube"><Play size={18} /></span>
                <span className="recent-lecture-copy">
                  <strong>{lecture.title}</strong>
                  <small>Transcript saved · {lecture.filename}</small>
                </span>
                <span className="feature-link">Open notes <Play size={15} /></span>
              </button>
            ))}
          </div>
        ) : (
          <div className="empty-state">
            <Play size={28} />
            <h3>No YouTube lectures yet</h3>
            <p>Processed transcripts will appear here.</p>
          </div>
        )}
      </section>
    </section>
  );
}

export default YouTubeSection;
