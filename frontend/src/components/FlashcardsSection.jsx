import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Layers,
  LoaderCircle,
  RotateCcw,
  Shuffle,
  X,
} from "lucide-react";
import api from "../services/api";

function FlashcardsSection({ initialLecture }) {
  const [lectures, setLectures] = useState([]);
  const [lectureId, setLectureId] = useState(initialLecture?.id || "");
  const [cards, setCards] = useState([]);
  const [cardsLectureId, setCardsLectureId] = useState("");
  const [cardLoadError, setCardLoadError] = useState(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [difficulty, setDifficulty] = useState("all");
  const [reviewState, setReviewState] = useState({});
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/lectures/")
      .then((response) => setLectures(response.data))
      .catch((requestError) => {
        setError(
          requestError.response?.data?.detail ||
          "Could not load your lectures."
        );
      });
  }, []);

  useEffect(() => {
    if (!lectureId) return;
    let cancelled = false;
    api.get(`/api/lectures/${lectureId}/flashcards`)
      .then((response) => {
        if (cancelled) return;
        setCards(response.data);
        setCardsLectureId(lectureId);
        setCardLoadError(null);
        setActiveIndex(0);
        setFlipped(false);
        setReviewState({});
      })
      .catch((requestError) => {
        if (cancelled) return;
        setCardLoadError({
          lectureId,
          message: requestError.response?.data?.detail ||
            "Could not load flashcards.",
        });
      });
    return () => {
      cancelled = true;
    };
  }, [lectureId]);

  const generateCards = async () => {
    if (!lectureId) return;
    setGenerating(true);
    setError("");
    try {
      const response = await api.post(
        `/api/lectures/${lectureId}/flashcards/generate`
      );
      setCards(response.data);
      setCardsLectureId(lectureId);
      setCardLoadError(null);
      setActiveIndex(0);
      setFlipped(false);
      setReviewState({});
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
        "Could not generate flashcards."
      );
    } finally {
      setGenerating(false);
    }
  };

  const moveCard = (direction) => {
    setActiveIndex((index) => Math.max(
      0,
      Math.min(filteredCards.length - 1, index + direction),
    ));
    setFlipped(false);
  };
  const filteredCards = cards.filter(
    (item) => difficulty === "all" || item.difficulty === difficulty,
  );
  const card = filteredCards[activeIndex];
  const reviewedCount = filteredCards.filter((item) => reviewState[item.id]).length;
  const needPracticeCount = filteredCards.filter(
    (item) => reviewState[item.id] === "practice",
  ).length;
  const sessionComplete = filteredCards.length > 0
    && reviewedCount === filteredCards.length;
  const loadingCards = Boolean(
    lectureId &&
    cardsLectureId !== lectureId &&
    cardLoadError?.lectureId !== lectureId
  );
  const loading = generating || loadingCards;
  const visibleError = error ||
    (cardLoadError?.lectureId === lectureId ? cardLoadError.message : "");

  return (
    <section className="feature-view">
      <div className="section-heading">
        <div>
          <h2>Flashcards</h2>
          <p>Recall a concept before flipping the card to reveal its answer.</p>
        </div>
      </div>

      <div className="feature-toolbar">
        <label htmlFor="flashcard-lecture">Lecture</label>
        <select
          id="flashcard-lecture"
          value={lectureId}
          onChange={(event) => {
            setError("");
            setLectureId(event.target.value);
          }}
        >
          <option value="">Choose a lecture</option>
          {lectures.map((lecture) => (
            <option key={lecture.id} value={lecture.id}>{lecture.title}</option>
          ))}
        </select>
        <label htmlFor="flashcard-difficulty">Difficulty</label>
        <select
          id="flashcard-difficulty"
          value={difficulty}
          onChange={(event) => {
            setDifficulty(event.target.value);
            setActiveIndex(0);
            setFlipped(false);
          }}
        >
          <option value="all">All levels</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
        <button
          className="primary-button"
          onClick={generateCards}
          disabled={!lectureId || generating || loadingCards}
        >
          <Layers size={17} /> Generate flashcards
        </button>
      </div>

      {visibleError && <p className="result-error" role="alert">{visibleError}</p>}
      {!loading && lectureId && cards.length > 0 && (
        <section className="flashcard-session-summary" aria-label="Flashcard session progress">
          <div><small>Cards in this view</small><strong>{filteredCards.length}</strong></div>
          <div><small>Reviewed this session</small><strong>{reviewedCount}</strong></div>
          <div><small>Need practice</small><strong>{needPracticeCount}</strong></div>
          <div className="flashcard-session-track">
            <span style={{ width: `${filteredCards.length ? (reviewedCount / filteredCards.length) * 100 : 0}%` }} />
          </div>
          <small>Session progress is kept in this browser session only.</small>
        </section>
      )}
      {loading && (
        <div className="empty-state">
          <LoaderCircle className="spin" />
          <p>Preparing your flashcards...</p>
        </div>
      )}
      {!loading && lectureId && cards.length === 0 && !error && (
        <div className="empty-state">
          <Layers size={30} />
          <h3>No flashcards for this lecture yet</h3>
          <p>Generate a set from the saved lecture notes.</p>
        </div>
      )}
      {!loading && lectureId && cards.length > 0 && filteredCards.length === 0 && (
        <div className="empty-state">
          <Layers size={30} />
          <h3>No cards at this difficulty</h3>
          <p>Choose another difficulty or show all levels.</p>
        </div>
      )}
      {!loading && !lectureId && (
        <div className="empty-state">
          <p>Upload or select a lecture to review flashcards.</p>
        </div>
      )}
      {!loading && cardsLectureId === lectureId && sessionComplete && (
        <div className="flashcard-complete">
          <span className="completion-icon"><Check size={25} /></span>
          <span className="eyebrow">SESSION COMPLETE</span>
          <h3>You reviewed {reviewedCount} cards.</h3>
          <p>{needPracticeCount} marked for another look. Your marks are session-only.</p>
          <button
            className="primary-button"
            onClick={() => {
              setReviewState({});
              setActiveIndex(0);
              setFlipped(false);
            }}
          >
            <RotateCcw size={16} /> Review again
          </button>
        </div>
      )}
      {!loading && cardsLectureId === lectureId && card && !sessionComplete && (
        <div className="flashcard-review">
          <button
            type="button"
            className={`flashcard-face${flipped ? " is-flipped" : ""}`}
            onClick={() => setFlipped((value) => !value)}
            aria-label={flipped ? "Show flashcard question" : "Reveal flashcard answer"}
          >
            <span className="hero-tag">
              {flipped ? "ANSWER" : "QUESTION"} · {card.topic} · {card.difficulty}
            </span>
            <strong>{flipped ? card.answer : card.question}</strong>
            {flipped && card.explanation && <small>{card.explanation}</small>}
            <span className="flip-hint"><RotateCcw size={15} /> Click to flip</span>
          </button>
          <div className="flashcard-controls">
            <button
              className="secondary-button"
              onClick={() => moveCard(-1)}
              disabled={activeIndex === 0}
            >
              <ArrowLeft size={16} /> Previous
            </button>
            <strong>{activeIndex + 1} / {filteredCards.length}</strong>
            <button
              className="secondary-button"
              onClick={() => moveCard(1)}
              disabled={activeIndex === filteredCards.length - 1}
            >
              Next <ArrowRight size={16} />
            </button>
            <button
              className="secondary-button"
              onClick={() => {
                setCards((current) => {
                  const shuffled = [...current];
                  for (let index = shuffled.length - 1; index > 0; index -= 1) {
                    const swapIndex = Math.floor(Math.random() * (index + 1));
                    [shuffled[index], shuffled[swapIndex]] = [
                      shuffled[swapIndex],
                      shuffled[index],
                    ];
                  }
                  return shuffled;
                });
                setActiveIndex(0);
                setFlipped(false);
              }}
              disabled={filteredCards.length < 2}
            >
              <Shuffle size={16} /> Shuffle
            </button>
          </div>
          {flipped && (
            <div className="flashcard-review-actions">
              <button
                className={`review-choice known-choice${reviewState[card.id] === "known" ? " chosen" : ""}`}
                onClick={() => setReviewState((current) => ({ ...current, [card.id]: "known" }))}
              >
                <Check size={16} /> Mark as known
              </button>
              <button
                className={`review-choice practice-choice${reviewState[card.id] === "practice" ? " chosen" : ""}`}
                onClick={() => setReviewState((current) => ({ ...current, [card.id]: "practice" }))}
              >
                <X size={16} /> Need practice
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default FlashcardsSection;
