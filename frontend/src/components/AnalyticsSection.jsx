import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  CircleCheck,
  LoaderCircle,
  Target,
  TrendingUp,
} from "lucide-react";
import api from "../services/api";

function AnalyticsSection() {
  const [analytics, setAnalytics] = useState(null);
  const [lectureCount, setLectureCount] = useState(null);
  const [quizCount, setQuizCount] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get("/api/analytics"),
      api.get("/api/lectures/"),
      api.get("/api/quizzes"),
    ])
      .then(([analyticsResponse, lecturesResponse, quizzesResponse]) => {
        setAnalytics(analyticsResponse.data);
        setLectureCount(lecturesResponse.data.length);
        setQuizCount(quizzesResponse.data.length);
      })
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load learning analytics."
        );
      })
      .finally(() => setLoading(false));
  }, []);

  const answered = analytics?.topics.reduce(
    (total, topic) => total + topic.total_answers,
    0,
  ) || 0;
  const correct = analytics?.topics.reduce(
    (total, topic) => total + topic.correct_answers,
    0,
  ) || 0;
  const overallAccuracy = answered ? Math.round((correct / answered) * 100) : 0;

  return (
    <section className="feature-view">
      <div className="section-heading">
        <div>
          <h2>Learning analytics</h2>
          <p>A clear picture of your learning, based on saved lectures and quiz answers.</p>
        </div>
      </div>
      {error && <p className="result-error" role="alert">{error}</p>}
      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Calculating your progress...</p>
        </div>
      )}
      {!loading && analytics?.topics.length === 0 && (
        <div className="empty-state">
          <Target size={30} />
          <h3>Your topic progress will appear here</h3>
          <p>Complete a quiz to see strong and weak topics based on your answers.</p>
        </div>
      )}
      {!loading && analytics?.topics.length > 0 && (
        <>
          <div className="analytics-stat-grid">
            <article className="analytics-stat stat-blue">
              <span className="stat-icon"><BookOpen size={19} /></span>
              <strong>{lectureCount ?? "—"}</strong>
              <small>Lectures studied</small>
            </article>
            <article className="analytics-stat stat-peach">
              <span className="stat-icon"><Activity size={19} /></span>
              <strong>{quizCount ?? "—"}</strong>
              <small>Saved quiz sets</small>
            </article>
            <article className="analytics-stat stat-mint">
              <span className="stat-icon"><CircleCheck size={19} /></span>
              <strong>{answered}</strong>
              <small>Answers submitted</small>
            </article>
            <article className="analytics-stat stat-lilac">
              <span className="stat-icon"><TrendingUp size={19} /></span>
              <strong>{overallAccuracy}%</strong>
              <small>Overall accuracy</small>
            </article>
          </div>

          <div className="analytics-content-grid">
            <article className="result-panel analytics-topic-panel">
              <div className="analytics-panel-heading">
                <div>
                  <h3>Topic performance</h3>
                  <p>Accuracy is calculated from all submitted answers for each topic.</p>
                </div>
                <BarChart3 size={21} />
              </div>
              <div className="topic-progress-list">
                {analytics.topics.map((topic) => (
                  <div className="topic-progress" key={topic.topic}>
                    <div>
                      <strong>{topic.topic}</strong>
                      <span>{topic.correct_answers}/{topic.total_answers} correct · {topic.accuracy}%</span>
                    </div>
                    <div
                      className="topic-progress-track"
                      role="progressbar"
                      aria-label={`${topic.topic} accuracy`}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={topic.accuracy}
                    >
                      <span
                        className={topic.accuracy < 70 ? "weak" : ""}
                        style={{ width: `${topic.accuracy}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </article>

            <aside className="analytics-side-column">
              <article className="result-panel topic-category-panel weak-category">
                <div className="category-title">
                  <span className="category-symbol"><Target size={19} /></span>
                  <div><h3>Topics to revisit</h3><small>{analytics.weak_topics.length} from quiz history</small></div>
                </div>
                {analytics.weak_topics.length ? (
                  analytics.weak_topics.slice(0, 5).map((topic) => (
                    <div className="category-topic" key={topic.topic}>
                      <span>{topic.topic}</span><strong>{topic.accuracy}%</strong>
                    </div>
                  ))
                ) : (
                  <p className="category-empty">No topics currently fall below 70% accuracy.</p>
                )}
              </article>
              <article className="result-panel topic-category-panel strong-category">
                <div className="category-title">
                  <span className="category-symbol"><CircleCheck size={19} /></span>
                  <div><h3>Strong topics</h3><small>{analytics.strong_topics.length} at 80% or higher</small></div>
                </div>
                {analytics.strong_topics.length ? (
                  analytics.strong_topics.slice(0, 5).map((topic) => (
                    <div className="category-topic" key={topic.topic}>
                      <span>{topic.topic}</span><strong>{topic.accuracy}%</strong>
                    </div>
                  ))
                ) : (
                  <p className="category-empty">Keep practicing to build your strong-topic list.</p>
                )}
              </article>
            </aside>
          </div>
          <aside className="analytics-insight">
            <span><TrendingUp size={20} /></span>
            <div>
              <strong>Focus from your quiz history</strong>
              <p>
                {analytics.weak_topics[0]
                  ? `${analytics.weak_topics[0].topic} is your lowest-scoring topic at ${analytics.weak_topics[0].accuracy}%. Use the revision planner for a focused review.`
                  : "Your current topic scores are all at or above 70%. Keep taking quizzes to refresh this picture."}
              </p>
            </div>
          </aside>
        </>
      )}
    </section>
  );
}

export default AnalyticsSection;
