import { useEffect, useState } from "react";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Brain,
  CalendarDays,
  CircleHelp,
  Layers,
  Lightbulb,
  LoaderCircle,
  Play,
  Sparkles,
  Target,
  UploadCloud,
} from "lucide-react";
import api from "../services/api";

const quickActions = [
  {
    label: "Upload lecture",
    description: "Turn a PDF into a study guide.",
    action: "upload",
    className: "quick-upload",
    icon: UploadCloud,
  },
  {
    label: "My lectures",
    description: "Open your saved notes.",
    action: "lectures",
    className: "quick-notes",
    icon: BookOpen,
  },
  {
    label: "Flashcards",
    description: "Practice active recall.",
    action: "flashcards",
    className: "quick-flashcards",
    icon: Layers,
  },
  {
    label: "Start a quiz",
    description: "Check what you remember.",
    action: "quizzes",
    className: "quick-quiz",
    icon: CircleHelp,
  },
  {
    label: "Analytics",
    description: "See topic-level progress.",
    action: "analytics",
    className: "quick-analytics",
    icon: BarChart3,
  },
  {
    label: "Learning memory",
    description: "Review what is remembered.",
    action: "memory",
    className: "quick-memory",
    icon: Brain,
  },
  {
    label: "Revision planner",
    description: "Build your next study session.",
    action: "revision",
    className: "quick-revision",
    icon: CalendarDays,
  },
];

function formatDate(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function DashboardSection({ onUpload, onNavigate, onOpenLecture, uploading }) {
  const [data, setData] = useState({
    lectures: null,
    analytics: null,
    quizzes: null,
    revision: null,
    memories: null,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    const requests = [
      api.get("/api/lectures/"),
      api.get("/api/analytics"),
      api.get("/api/quizzes"),
      api.get("/api/revision-plan"),
      api.get("/api/memory"),
    ];

    Promise.allSettled(requests)
      .then((results) => {
        if (cancelled) return;
        const nextData = {};
        const keys = ["lectures", "analytics", "quizzes", "revision", "memories"];
        const failures = [];
        results.forEach((result, index) => {
          const key = keys[index];
          if (result.status === "fulfilled") {
            nextData[key] = result.value.data;
          } else {
            nextData[key] = null;
            failures.push(key);
          }
        });
        setData(nextData);
        if (failures.length) {
          setError(`Some learning data could not be loaded: ${failures.join(", ")}.`);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const topicStats = data.analytics?.topics || [];
  const answerTotals = topicStats.reduce(
    (totals, topic) => ({
      correct: totals.correct + topic.correct_answers,
      answered: totals.answered + topic.total_answers,
    }),
    { correct: 0, answered: 0 },
  );
  const accuracy = answerTotals.answered
    ? Math.round((answerTotals.correct / answerTotals.answered) * 100)
    : null;
  const pendingTasks = (data.revision || []).filter((task) => !task.completed);
  const nextRecommendation = pendingTasks[0];
  const weakestTopic = data.analytics?.weak_topics?.[0];
  const weakTopics = data.analytics?.weak_topics || [];
  const weakTopicShare = topicStats.length
    ? Math.round((weakTopics.length / topicStats.length) * 100)
    : null;
  const recentLectures = (data.lectures || []).slice(0, 3);

  return (
    <section className="dashboard-page">
      {error && <p className="result-error" role="alert">{error}</p>}

      <div className="dashboard-top-grid">
        <section className="hero dashboard-hero">
          <div className="dashboard-hero-copy">
            <span className="hero-tag"><Sparkles size={15} /> YOUR AI LEARNING COMPANION</span>
            <h1><span className="welcome-wave" aria-hidden="true">👋</span> Welcome back, learner!</h1>
            <p>Keep learning, one clear idea at a time.</p>
            <button className="primary-button" onClick={onUpload} disabled={uploading}>
              <UploadCloud size={17} />
              {uploading ? "Processing lecture..." : "Upload lecture"}
              <ArrowRight size={16} />
            </button>
          </div>
          <div className="dashboard-illustration" aria-hidden="true">
            <span className="illustration-sun"><Lightbulb size={38} /></span>
            <span className="illustration-spark spark-one"><Sparkles size={18} /></span>
            <span className="illustration-spark spark-two"><Sparkles size={14} /></span>
            <svg className="illustration-books" viewBox="0 0 320 200" role="presentation">
              <defs>
                <linearGradient id="book-purple" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#b79af2" />
                  <stop offset="1" stopColor="#7758cf" />
                </linearGradient>
                <linearGradient id="book-peach" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#ffc28b" />
                  <stop offset="1" stopColor="#f28b69" />
                </linearGradient>
                <linearGradient id="book-blue" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#79c4ff" />
                  <stop offset="1" stopColor="#398ddd" />
                </linearGradient>
                <filter id="book-shadow" x="-20%" y="-20%" width="140%" height="160%">
                  <feDropShadow dx="0" dy="8" stdDeviation="6" floodColor="#72507d" floodOpacity=".22" />
                </filter>
              </defs>
              <ellipse cx="164" cy="177" rx="116" ry="12" fill="#805b7640" />
              <g filter="url(#book-shadow)">
                <path d="m55 119 178-17 38 20-179 19z" fill="url(#book-purple)" />
                <path d="m55 119 37 22v29l-37-22z" fill="#6c4dbb" />
                <path d="m92 141 179-19v28L92 170z" fill="#8969dc" />
                <path d="m98 147 167-18v15l-167 18z" fill="#f8f5ff" />
                <path d="m103 151 157-17M103 156l157-17M103 161l157-17" stroke="#d8d0eb" strokeWidth="1" />
              </g>
              <g filter="url(#book-shadow)">
                <path d="m42 80 179-18 40 20L82 102z" fill="url(#book-peach)" />
                <path d="m42 80 40 22v28l-40-22z" fill="#df795f" />
                <path d="m82 102 179-20v28L82 130z" fill="#f39770" />
                <path d="m88 108 167-18v15L88 123z" fill="#fff8ed" />
                <path d="m94 112 155-17M94 117l155-17" stroke="#eadfd4" strokeWidth="1" />
              </g>
              <g filter="url(#book-shadow)">
                <path d="m67 42 164-17 35 19-165 19z" fill="url(#book-blue)" />
                <path d="m67 42 34 21v27L67 70z" fill="#347fca" />
                <path d="m101 63 165-19v27L101 90z" fill="#4e9fe8" />
                <path d="m145 49 18 10 18-14v21M145 49v18M163 59v17" fill="none" stroke="#fff" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" />
              </g>
            </svg>
          </div>
        </section>

        <aside className="dashboard-progress-card">
          <div className="progress-card-heading">
            <span><BarChart3 size={20} /></span>
            <h2>Your Progress</h2>
          </div>
          <div
            className="progress-ring"
            style={{ "--progress": `${accuracy ?? 0}%` }}
            role="img"
            aria-label={accuracy === null ? "Average quiz accuracy unavailable" : `Average quiz accuracy ${accuracy}%`}
          >
            <div>
              <strong>{accuracy === null ? "—" : `${accuracy}%`}</strong>
              <small>Avg. score</small>
            </div>
          </div>
          <div className="progress-card-stats">
            <div>
              <small>Lectures</small>
              <strong>{data.lectures?.length ?? (loading ? "…" : "—")}</strong>
            </div>
            <div>
              <small>Saved quizzes</small>
              <strong>{data.quizzes?.length ?? (loading ? "…" : "—")}</strong>
            </div>
          </div>
          <p className="progress-card-footnote">
            {data.analytics
              ? `${answerTotals.answered} quiz answers recorded`
              : "Quiz progress appears here after your first attempt."}
          </p>
        </aside>
      </div>

      <section className="dashboard-section">
        <div className="dashboard-section-heading">
          <div className="quick-actions-heading">
            <span aria-hidden="true">🚀</span>
            <h2>Quick Actions</h2>
          </div>
          <p>Pick up wherever you want to learn next.</p>
        </div>
        <div className="quick-action-grid">
          {quickActions.map(({ label, description, action, className, icon: Icon }) => (
            <button
              className={`quick-action-card ${className}`}
              key={action}
              onClick={() => (action === "upload" ? onUpload() : onNavigate(action))}
              disabled={action === "upload" && uploading}
            >
              <span className="quick-action-icon"><Icon size={23} /></span>
              <span className="quick-action-title">{label}</span>
              <span className="quick-action-description">{description}</span>
              <ArrowRight className="quick-action-arrow" size={17} />
            </button>
          ))}
        </div>
      </section>

      <section className="dashboard-insights">
        <article className="dashboard-panel progress-panel">
          <div className="panel-heading">
            <div className="panel-title-icon blue-icon"><BarChart3 size={19} /></div>
            <div>
              <h2>Your Learning Progress</h2>
              <p>Topic accuracy from your saved quiz answers</p>
            </div>
            <button className="text-button" onClick={() => onNavigate("analytics")}>
              View analytics <ArrowRight size={15} />
            </button>
          </div>

          {loading && topicStats.length === 0 ? (
            <div className="dashboard-empty"><LoaderCircle className="spin" /> Loading progress...</div>
          ) : topicStats.length ? (
            <div className="dashboard-topic-list">
              {topicStats.slice(0, 5).map((topic) => (
                <div className="dashboard-topic" key={topic.topic}>
                  <div className="dashboard-topic-label">
                    <strong>{topic.topic}</strong>
                    <span>{topic.correct_answers}/{topic.total_answers} · {topic.accuracy}%</span>
                  </div>
                  <div className="dashboard-topic-track">
                    <span
                      className={topic.accuracy < 70 ? "topic-weak" : "topic-strong"}
                      style={{ width: `${topic.accuracy}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="dashboard-empty">
              <Target size={23} />
              <p>Topic progress will appear after you submit a quiz.</p>
            </div>
          )}
        </article>

        <article className="dashboard-panel weak-topics-panel">
          <div className="panel-heading">
            <div className="panel-title-icon coral-icon"><Target size={19} /></div>
            <div>
              <h2>Weak Topics</h2>
              <p>Based on your saved quiz answers</p>
            </div>
          </div>
          {weakTopics.length ? (
            <div className="weak-topic-summary">
              <div
                className="weak-topic-ring"
                style={{ "--topic-share": `${weakTopicShare ?? 0}%` }}
                role="img"
                aria-label={`${weakTopics.length} of ${topicStats.length} topics need practice`}
              >
                <span>
                  <strong>{weakTopicShare === null ? "—" : `${weakTopicShare}%`}</strong>
                  <small>Need practice</small>
                </span>
              </div>
              <div className="weak-topic-list">
                {weakTopics.slice(0, 3).map((topic, index) => (
                  <div className="weak-topic-row" key={topic.topic}>
                    <span className={`weak-topic-dot dot-${index % 3}`} />
                    <span title={topic.topic}>{topic.topic}</span>
                    <strong>{topic.accuracy}%</strong>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="dashboard-empty compact-empty">
              <p>
                {data.analytics
                  ? "No weak topics identified from your current quiz answers."
                  : "Topic data is unavailable right now."}
              </p>
            </div>
          )}
          <div className="recommendation-card">
            <span className="recommendation-icon"><Lightbulb size={21} /></span>
            <div>
              <strong>{nextRecommendation ? "Next revision task" : "AI Recommendation"}</strong>
              <p>
                {nextRecommendation?.activity
                  || (weakestTopic
                    ? `Focus on ${weakestTopic.topic}. Try a few questions and review the basics.`
                    : "Take a quiz to get a topic-based study recommendation.")}
              </p>
            </div>
            <button
              className="recommendation-link"
              onClick={() => onNavigate("revision")}
              aria-label="Open revision planner"
            >
              <ArrowRight size={17} />
            </button>
          </div>
        </article>
      </section>

      <section className="dashboard-panel recent-panel">
        <div className="panel-heading">
          <div className="panel-title-icon mint-icon"><BookOpen size={19} /></div>
          <div>
            <h2>Recently studied</h2>
            <p>Your most recently saved lectures</p>
          </div>
          <button className="text-button" onClick={() => onNavigate("lectures")}>
            All lectures <ArrowRight size={15} />
          </button>
        </div>
        {recentLectures.length ? (
          <div className="recent-lecture-list">
            {recentLectures.map((lecture) => (
              <button
                className="recent-lecture"
                key={lecture.id}
                onClick={() => onOpenLecture(lecture)}
              >
                <span className={`recent-lecture-icon ${lecture.source_type === "youtube" ? "lecture-youtube" : "lecture-pdf"}`}>
                  {lecture.source_type === "youtube" ? <Play size={18} /> : <BookOpen size={18} />}
                </span>
                <span className="recent-lecture-copy">
                  <strong>{lecture.title}</strong>
                  <small>{lecture.source_type === "youtube" ? "YouTube transcript" : `${lecture.pages} page PDF`}</small>
                </span>
                <small className="recent-lecture-date">{formatDate(lecture.created_at)}</small>
                <ArrowRight size={17} />
              </button>
            ))}
          </div>
        ) : (
          <div className="dashboard-empty">
            <p>Your saved lectures will appear here after processing.</p>
          </div>
        )}
      </section>
    </section>
  );
}

export default DashboardSection;
