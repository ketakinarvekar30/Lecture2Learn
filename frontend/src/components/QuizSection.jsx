import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  CircleHelp,
  LoaderCircle,
  RotateCcw,
} from "lucide-react";
import api from "../services/api";

function QuizSection({ initialLecture }) {
  const [lectures, setLectures] = useState([]);
  const [quizzes, setQuizzes] = useState([]);
  const [attempt, setAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const [currentIndex, setCurrentIndex] = useState(0);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadQuizzes = async () => {
    const [lectureResponse, quizResponse] = await Promise.all([
      api.get("/api/lectures/"),
      api.get("/api/quizzes"),
    ]);
    setLectures(lectureResponse.data);
    setQuizzes(quizResponse.data);
  };

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.get("/api/lectures/"), api.get("/api/quizzes")])
      .then(([lectureResponse, quizResponse]) => {
        if (cancelled) return;
        setLectures(lectureResponse.data);
        setQuizzes(quizResponse.data);
      })
      .catch((requestError) => {
        if (cancelled) return;
        setError(
          requestError.response?.data?.detail ||
          "Could not load quizzes."
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const generateQuiz = async (lectureId) => {
    setLoading(true);
    setError("");
    try {
      const response = await api.post(
        `/api/lectures/${lectureId}/quizzes/generate`
      );
      await loadQuizzes();
      await startAttempt(response.data.id);
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not generate a quiz."
      );
    } finally {
      setLoading(false);
    }
  };

  const startAttempt = async (quizId) => {
    setLoading(true);
    setError("");
    try {
      const response = await api.post(`/api/quizzes/${quizId}/attempts`);
      setAttempt(response.data);
      setAnswers({});
      setCurrentIndex(0);
      setResult(null);
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not start this quiz."
      );
    } finally {
      setLoading(false);
    }
  };

  const submitAttempt = async () => {
    if (!attempt) return;
    setSubmitting(true);
    setError("");
    try {
      const response = await api.post(
        `/api/quiz-attempts/${attempt.attempt_id}/submit`,
        {
          answers: attempt.questions.map((question) => ({
            question_id: question.id,
            selected_option: answers[question.id] || null,
          })),
        }
      );
      setResult(response.data);
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not submit your quiz."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const leaveQuiz = () => {
    setAttempt(null);
    setResult(null);
    setAnswers({});
    loadQuizzes().catch((requestError) => {
      setError(
        requestError.response?.data?.detail ||
        "Could not refresh the quiz list."
      );
    });
  };

  const questions = result?.questions || attempt?.questions || [];
  const question = questions[currentIndex];
  const topicResults = result?.questions.reduce((topics, item) => {
    const current = topics[item.topic] || { correct: 0, total: 0 };
    current.total += 1;
    current.correct += Number(item.is_correct);
    topics[item.topic] = current;
    return topics;
  }, {}) || {};

  return (
    <section className="feature-view">
      <div className="section-heading">
        <div>
          <h2>Practice quizzes</h2>
          <p>Answer from memory; correct answers are shown after submission.</p>
        </div>
      </div>

      {error && <p className="result-error" role="alert">{error}</p>}
      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Loading your quiz...</p>
        </div>
      )}

      {!loading && !attempt && (
        <>
          <div className="feature-subheading">
            <h3>Your quizzes</h3>
            <span>{quizzes.length} saved {quizzes.length === 1 ? "quiz" : "quizzes"}</span>
          </div>
          {quizzes.length === 0 && (
            <div className="empty-state">
              <CircleHelp size={30} />
              <h3>No quizzes yet</h3>
              <p>Generate a quiz from a saved lecture to begin practicing.</p>
            </div>
          )}
          <div className="quiz-selection-grid">
            {quizzes.map((quiz) => (
              <article className="quiz-selection-card" key={quiz.id}>
                <span className="quiz-selection-icon"><CircleHelp size={21} /></span>
                <div className="quiz-selection-copy">
                  <small>{lectures.find((lecture) => lecture.id === quiz.lecture_id)?.title || "Saved lecture"}</small>
                  <h3>{quiz.title}</h3>
                  <span>{quiz.question_count} questions</span>
                </div>
                <button
                  className="secondary-button"
                  onClick={() => startAttempt(quiz.id)}
                >
                  Start quiz <ArrowRight size={15} />
                </button>
              </article>
            ))}
          </div>

          {lectures.length > 0 && (
            <>
              <div className="feature-subheading">
                <h3>Generate from a lecture</h3>
                {initialLecture && (
                  <span>Selected: {initialLecture.title}</span>
                )}
              </div>
              <div className="quiz-generate-list">
                {(initialLecture
                  ? lectures.filter((lecture) => lecture.id === initialLecture.id)
                  : lectures
                ).map((lecture) => (
                  <div className="quiz-generate-item" key={lecture.id}>
                    <span className="quiz-selection-icon generate-icon"><BookOpen size={20} /></span>
                    <span className="feature-list-copy">
                      <strong>{lecture.title}</strong>
                      <small>{lecture.source_type === "youtube" ? "Transcript" : `${lecture.pages} pages`}</small>
                    </span>
                    <button
                      className="secondary-button"
                      onClick={() => generateQuiz(lecture.id)}
                    >
                      Generate quiz
                    </button>
                  </div>
                ))}
              </div>
            </>
          )}
        </>
      )}

      {!loading && attempt && !result && question && (
        <div className="quiz-player">
          <div className="quiz-progress">
            <button className="text-button" onClick={leaveQuiz}>
              <ArrowLeft size={16} /> Exit quiz
            </button>
            <span>{attempt.title} · Question {currentIndex + 1} of {questions.length}</span>
          </div>
          <div className="quiz-question-steps" aria-label="Quiz question navigation">
            {questions.map((item, index) => (
              <button
                className={`${index === currentIndex ? "current" : ""}${answers[item.id] ? " answered" : ""}`}
                key={item.id}
                onClick={() => setCurrentIndex(index)}
                aria-label={`Go to question ${index + 1}${answers[item.id] ? ", answered" : ", unanswered"}`}
                aria-current={index === currentIndex ? "step" : undefined}
              >
                {index + 1}
              </button>
            ))}
          </div>
          <div className="quiz-progress-track">
            <span style={{ width: `${((currentIndex + 1) / questions.length) * 100}%` }} />
          </div>
          <article className="result-panel">
            <span className="hero-tag">{question.topic} · {question.difficulty}</span>
            <h3>{question.question}</h3>
            <div className="quiz-options">
              {question.options.map((option) => (
                <button
                  key={option.key}
                  className={`quiz-option${answers[question.id] === option.key ? " selected" : ""}`}
                  onClick={() => setAnswers((current) => ({
                    ...current,
                    [question.id]: option.key,
                  }))}
                >
                  <strong>{option.key}</strong>
                  <span>{option.text}</span>
                </button>
              ))}
            </div>
          </article>
          <div className="flashcard-controls">
            <button
              className="secondary-button"
              onClick={() => setCurrentIndex((index) => index - 1)}
              disabled={currentIndex === 0}
            >
              <ArrowLeft size={16} /> Previous
            </button>
            <button
              className="secondary-button"
              onClick={() => setCurrentIndex((index) => index + 1)}
              disabled={currentIndex === questions.length - 1}
            >
              Next <ArrowRight size={16} />
            </button>
            <button
              className="primary-button"
              onClick={submitAttempt}
              disabled={submitting}
            >
              {submitting ? <LoaderCircle className="spin" size={16} /> : <RotateCcw size={16} />}
              Submit quiz
            </button>
          </div>
        </div>
      )}

      {!loading && result && (
        <div className="quiz-results">
          <div className="result-panel quiz-score">
            <span className="hero-tag"><CheckCircle2 size={15} /> QUIZ COMPLETE</span>
            <h3>{result.score} / {result.total_questions} correct</h3>
            <p>{result.percentage}%</p>
          </div>
          <article className="result-panel topic-results-panel">
            <h3>Topic-wise performance</h3>
            <div className="topic-result-grid">
              {Object.entries(topicResults).map(([topic, score]) => (
                <div className="topic-result-card" key={topic}>
                  <span>{topic}</span>
                  <strong>{score.correct}/{score.total}</strong>
                  <small>{Math.round((score.correct / score.total) * 100)}% correct</small>
                </div>
              ))}
            </div>
          </article>
          {result.questions.map((item, index) => (
            <article className="result-panel" key={item.id}>
              <span className={`answer-status${item.is_correct ? " correct" : " incorrect"}`}>
                {item.is_correct ? "Correct" : "Review this answer"}
              </span>
              <h3>{index + 1}. {item.question}</h3>
              <p>Your answer: {item.selected_option || "Not answered"} · Correct: {item.correct_option}</p>
              <p>{item.explanation}</p>
            </article>
          ))}
          <div className="section-actions">
            <button
              className="primary-button"
              onClick={() => startAttempt(attempt.quiz_id)}
            >
              <RotateCcw size={16} /> Retry quiz
            </button>
            <button className="secondary-button" onClick={leaveQuiz}>
              Back to quizzes
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

export default QuizSection;
