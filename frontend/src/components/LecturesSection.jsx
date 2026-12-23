import { useEffect, useState } from "react";
import {
  BookOpen,
  FileText,
  Play,
  Search,
  UploadCloud,
} from "lucide-react";
import api from "../services/api";

function LecturesSection({ onOpenLecture, onUpload }) {
  const [lectures, setLectures] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [dateFilter, setDateFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("newest");
  const [referenceTime, setReferenceTime] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/lectures/")
      .then((response) => {
        setLectures(response.data);
        setReferenceTime(Date.now());
      })
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load your lectures."
        );
      })
      .finally(() => setLoading(false));
  }, []);

  const filteredLectures = lectures
    .filter((lecture) => {
      const query = searchTerm.trim().toLocaleLowerCase();
      const matchesSearch = !query
        || `${lecture.title} ${lecture.filename}`.toLocaleLowerCase().includes(query);
      const matchesSource = sourceFilter === "all"
        || lecture.source_type === sourceFilter;
      const uploadedAt = lecture.created_at ? new Date(lecture.created_at) : null;
      const age = uploadedAt && referenceTime !== null
        ? referenceTime - uploadedAt.getTime()
        : null;
      const matchesDate = dateFilter === "all"
        || (age !== null && dateFilter === "week" && age <= 7 * 24 * 60 * 60 * 1000)
        || (age !== null && dateFilter === "month" && age <= 30 * 24 * 60 * 60 * 1000);
      return matchesSearch && matchesSource && matchesDate;
    })
    .sort((left, right) => {
      if (sortOrder === "title") return left.title.localeCompare(right.title);
      const leftDate = new Date(left.created_at || 0).getTime();
      const rightDate = new Date(right.created_at || 0).getTime();
      return sortOrder === "oldest" ? leftDate - rightDate : rightDate - leftDate;
    });

  return (
    <section className="feature-view">
      <div className="section-heading lectures-heading">
        <div>
          <h2>My lectures</h2>
          <p>All your learning materials in one place.</p>
        </div>
        <button className="primary-button" onClick={onUpload}>
          <UploadCloud size={17} /> Upload new lecture
        </button>
      </div>

      {error && <p className="result-error" role="alert">{error}</p>}
      {loading && (
        <div className="lecture-card-grid" aria-label="Loading lectures">
          {[0, 1, 2].map((index) => (
            <div className="lecture-skeleton" key={index}>
              <span />
              <span />
              <span />
            </div>
          ))}
        </div>
      )}
      {!loading && !error && lectures.length === 0 && (
        <div className="empty-state">
          <BookOpen size={30} />
          <h3>No lectures yet</h3>
          <p>Upload a text-based PDF from the dashboard to get started.</p>
        </div>
      )}
      {!loading && !error && lectures.length > 0 && (
        <>
          <div className="lecture-toolbar">
            <label className="lecture-search">
              <Search size={17} />
              <input
                type="search"
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
                placeholder="Search your lecture library"
                aria-label="Search lectures"
              />
            </label>
            <label>
              <span>Source</span>
              <select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}>
                <option value="all">All sources</option>
                <option value="pdf">PDF lectures</option>
                <option value="youtube">YouTube</option>
              </select>
            </label>
            <label>
              <span>Uploaded</span>
              <select value={dateFilter} onChange={(event) => setDateFilter(event.target.value)}>
                <option value="all">Any time</option>
                <option value="week">Past 7 days</option>
                <option value="month">Past 30 days</option>
              </select>
            </label>
            <label>
              <span>Sort</span>
              <select value={sortOrder} onChange={(event) => setSortOrder(event.target.value)}>
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="title">Title A–Z</option>
              </select>
            </label>
          </div>
          {filteredLectures.length === 0 ? (
            <div className="empty-state">
              <Search size={27} />
              <h3>No matching lectures</h3>
              <p>Try another title or change the source and date filters.</p>
            </div>
          ) : (
            <div className="lecture-card-grid">
              {filteredLectures.map((lecture, index) => (
                <article className={`lecture-card lecture-tone-${index % 4}`} key={lecture.id}>
                  <div className="lecture-card-top">
                    <span className={`lecture-type-icon ${lecture.source_type === "youtube" ? "youtube-type" : "pdf-type"}`}>
                      {lecture.source_type === "youtube" ? <Play size={20} /> : <FileText size={20} />}
                    </span>
                    <span className="ready-badge"><span /> Study materials ready</span>
                  </div>
                  <h3>{lecture.title}</h3>
                  <p className="lecture-file">{lecture.filename}</p>
                  <div className="lecture-card-meta">
                    <span><BookOpen size={15} /> {lecture.source_type === "youtube" ? "Transcript" : `${lecture.pages} pages`}</span>
                    <span>{lecture.created_at ? new Date(lecture.created_at).toLocaleDateString() : "Date unavailable"}</span>
                  </div>
                  <div className="lecture-card-footer">
                    <span><span className="summary-dot" /> Summary & notes saved</span>
                    <button className="secondary-button" onClick={() => onOpenLecture(lecture)}>
                      Open lecture <BookOpen size={15} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default LecturesSection;
