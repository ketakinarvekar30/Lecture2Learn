import hashlib
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import (
    QuizAnswer,
    QuizAttempt,
    QuizQuestion,
    RevisionTask,
    Student,
    StudentMemory,
    TopicProgress,
)

LOCAL_STUDENT_ID = 1
WEAK_TOPIC_THRESHOLD = 0.7
STRONG_TOPIC_THRESHOLD = 0.8
MEMORY_CATEGORIES = {
    "learning_preference",
    "weak_concept",
    "repeated_misconception",
    "strong_concept",
    "learning_goal",
    "progress_update",
}
MEMORY_STOP_WORDS = {
    "about",
    "after",
    "also",
    "and",
    "are",
    "because",
    "been",
    "but",
    "can",
    "for",
    "from",
    "have",
    "into",
    "more",
    "most",
    "not",
    "that",
    "the",
    "their",
    "then",
    "there",
    "these",
    "this",
    "those",
    "with",
    "you",
    "your",
}


def get_local_student(db: Session) -> Student:
    student = db.query(Student).filter(Student.id == LOCAL_STUDENT_ID).first()
    if student is None:
        student = Student(id=LOCAL_STUDENT_ID, display_name="Learner")
        db.add(student)
        db.flush()
    return student


def _memory_terms(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[^\W_]{3,}", value.casefold())
        if token not in MEMORY_STOP_WORDS
    }


def retrieve_relevant_memories(
    db: Session,
    context_text: str | None = None,
    limit: int = 12,
) -> list[StudentMemory]:
    if limit <= 0:
        return []

    memories = (
        db.query(StudentMemory)
        .filter(StudentMemory.student_id == LOCAL_STUDENT_ID)
        .order_by(StudentMemory.updated_at.desc(), StudentMemory.id.desc())
        .all()
    )
    if not memories:
        return []

    query_terms = _memory_terms((context_text or "")[:50000])
    scored_memories = []
    for order, memory in enumerate(memories):
        memory_terms = _memory_terms(
            f"{memory.memory_key} {memory.content} {memory.reason or ''}"
        )
        overlap = len(query_terms & memory_terms)
        category = memory.memory_type
        always_relevant = category in {
            "learning_preference",
            "learning_goal",
        }
        if query_terms and overlap == 0 and not always_relevant:
            continue

        score = overlap * 2 + memory.confidence
        if category == "learning_preference":
            score += 6
        elif category == "learning_goal":
            score += 4
        elif category == "repeated_misconception":
            score += 1
        scored_memories.append((score, order, memory))

    if query_terms and not scored_memories:
        scored_memories = [
            (memory.confidence, order, memory)
            for order, memory in enumerate(memories)
            if memory.memory_type == "progress_update"
        ][:1]

    scored_memories.sort(key=lambda item: (-item[0], item[1]))
    return [memory for _, _, memory in scored_memories[:limit]]


def get_relevant_memories(
    db: Session,
    context_text: str | None = None,
    limit: int = 12,
) -> list[str]:
    memories = retrieve_relevant_memories(db, context_text, limit)
    return [
        (
            f"{memory.memory_type} (confidence {memory.confidence:.0%}; "
            f"source {memory.source_type or 'unspecified'}): {memory.content} "
            f"Why: {memory.reason}"
        )
        for memory in memories
    ]


def get_preferred_language(db: Session) -> str | None:
    preference = (
        db.query(StudentMemory)
        .filter(
            StudentMemory.student_id == LOCAL_STUDENT_ID,
            StudentMemory.memory_key == "preference:preferred_language",
        )
        .first()
    )
    if preference is None:
        return None
    return preference.content.partition(":")[2].strip() or None


def upsert_memory(
    db: Session,
    *,
    memory_key: str,
    memory_type: str,
    content: str,
    confidence: float,
    reason: str,
    source_type: str | None = None,
    source_id: int | None = None,
) -> StudentMemory:
    if memory_type not in MEMORY_CATEGORIES:
        raise ValueError(f"Unsupported memory category: {memory_type}")
    if not 0 <= confidence <= 1:
        raise ValueError("Memory confidence must be between 0 and 1.")
    if not content.strip() or not reason.strip():
        raise ValueError("Memory content and reason are required.")

    student = get_local_student(db)
    memory = (
        db.query(StudentMemory)
        .filter(
            StudentMemory.student_id == student.id,
            StudentMemory.memory_key == memory_key,
        )
        .first()
    )
    if memory is None:
        memory = StudentMemory(
            student_id=student.id,
            memory_key=memory_key,
            memory_type=memory_type,
            content=content.strip(),
            confidence=confidence,
            reason=reason.strip(),
            source_type=source_type,
            source_id=source_id,
        )
        db.add(memory)

    memory.memory_type = memory_type
    memory.content = content.strip()
    memory.confidence = confidence
    memory.reason = reason.strip()
    memory.source_type = source_type
    memory.source_id = source_id
    return memory


def _option_text(question: QuizQuestion, option: str | None) -> str | None:
    if option not in {"A", "B", "C", "D"}:
        return None
    return getattr(question, f"option_{option.lower()}")


def _normalise_answer(value: str) -> str:
    return re.sub(r"[^\w]+", " ", value.casefold()).strip()


def record_quiz_progress(
    db: Session,
    attempt: QuizAttempt,
    questions: list[QuizQuestion],
    selected_options: dict[int, str | None],
) -> None:
    student = get_local_student(db)
    grouped: dict[str, list[tuple[QuizQuestion, str | None]]] = {}

    for question in questions:
        topic = question.topic.strip() or "General"
        grouped.setdefault(topic, []).append(
            (question, selected_options.get(question.id))
        )

    for topic, topic_answers in grouped.items():
        progress = (
            db.query(TopicProgress)
            .filter(
                TopicProgress.student_id == student.id,
                TopicProgress.topic == topic,
            )
            .first()
        )
        if progress is None:
            progress = TopicProgress(
                student_id=student.id,
                topic=topic,
                correct_answers=0,
                total_answers=0,
                accuracy=0,
            )
            db.add(progress)

        correct_in_attempt = sum(
            selected == question.correct_option
            for question, selected in topic_answers
        )
        progress.correct_answers += correct_in_attempt
        progress.total_answers += len(topic_answers)
        progress.accuracy = progress.correct_answers / progress.total_answers

        topic_digest = hashlib.sha256(topic.casefold().encode("utf-8")).hexdigest()[:20]
        if progress.accuracy < WEAK_TOPIC_THRESHOLD:
            memory_type = "weak_concept"
        elif progress.accuracy >= STRONG_TOPIC_THRESHOLD:
            memory_type = "strong_concept"
        else:
            memory_type = "progress_update"
        confidence = min(
            0.95,
            0.45
            + min(progress.total_answers, 10) * 0.05
            + abs(progress.accuracy - 0.5) * 0.2,
        )
        upsert_memory(
            db,
            memory_key=f"topic:{topic_digest}",
            memory_type=memory_type,
            content=(
                f"{topic}: {progress.correct_answers} of "
                f"{progress.total_answers} answers correct "
                f"({progress.accuracy:.0%} overall accuracy)."
            ),
            confidence=confidence,
            reason=(
                f"Based on {progress.total_answers} submitted quiz answers; "
                f"updated after attempt {attempt.id}."
            ),
            source_type="quiz_attempt",
            source_id=attempt.id,
        )

    historical_answers = (
        db.query(QuizAnswer, QuizQuestion, QuizAttempt)
        .join(QuizAttempt, QuizAnswer.attempt_id == QuizAttempt.id)
        .join(QuizQuestion, QuizAnswer.question_id == QuizQuestion.id)
        .filter(
            QuizAttempt.submitted.is_(True),
            QuizAttempt.id != attempt.id,
            QuizAnswer.is_correct.is_(False),
            QuizAnswer.selected_option.is_not(None),
        )
        .order_by(QuizAttempt.submitted_at.desc(), QuizAnswer.id.desc())
        .limit(500)
        .all()
    )

    misconception_evidence: dict[
        tuple[str, str],
        list[tuple[int, QuizQuestion, str, str]],
    ] = {}

    def add_misconception_evidence(
        attempt_id: int,
        question: QuizQuestion,
        selected_option: str | None,
    ) -> None:
        if selected_option is None or selected_option == question.correct_option:
            return
        selected_text = _option_text(question, selected_option)
        correct_text = _option_text(question, question.correct_option)
        if not selected_text or not correct_text:
            return
        topic = question.topic.strip() or "General"
        key = (topic.casefold(), _normalise_answer(selected_text))
        if not key[1]:
            return
        misconception_evidence.setdefault(key, []).append(
            (attempt_id, question, selected_text, correct_text)
        )

    for answer, question, previous_attempt in historical_answers:
        add_misconception_evidence(
            previous_attempt.id,
            question,
            answer.selected_option,
        )
    for question in questions:
        add_misconception_evidence(
            attempt.id,
            question,
            selected_options.get(question.id),
        )

    for evidence in misconception_evidence.values():
        question_ids = {question.id for _, question, _, _ in evidence}
        attempt_ids = {attempt_id for attempt_id, _, _, _ in evidence}
        if len(evidence) < 2 or (
            len(question_ids) < 2 and len(attempt_ids) < 2
        ):
            continue

        source_question = evidence[-1][1]
        topic = source_question.topic.strip() or "General"
        wrong_answer = evidence[-1][2]
        correct_answers = list(dict.fromkeys(item[3] for item in evidence))[:3]
        explanations = list(
            dict.fromkeys(
                f"{question.question}: {question.explanation}"
                for _, question, _, _ in evidence
                if question.explanation.strip()
            )
        )[:3]
        topic_digest = hashlib.sha256(
            topic.casefold().encode("utf-8")
        ).hexdigest()[:16]
        answer_digest = hashlib.sha256(
            _normalise_answer(wrong_answer).encode("utf-8")
        ).hexdigest()[:16]
        upsert_memory(
            db,
            memory_key=f"misconception:{topic_digest}:{answer_digest}",
            memory_type="repeated_misconception",
            content=(
                f"In {topic}, you repeatedly chose '{wrong_answer}'. "
                f"Related correct answers include: {', '.join(correct_answers)}."
            ),
            confidence=min(0.95, 0.55 + min(len(evidence), 5) * 0.08),
            reason=(
                f"Observed in {len(evidence)} incorrect responses across "
                f"{len(question_ids)} quiz questions. Explanations: "
                f"{' | '.join(explanations)}"
            ),
            source_type="quiz_attempt",
            source_id=attempt.id,
        )

    total_questions = attempt.total_questions
    if total_questions:
            topic_names = ", ".join(sorted(grouped))
            upsert_memory(
                db,
                memory_key="progress:latest_quiz",
                memory_type="progress_update",
                content=(
                    f"Latest quiz: {attempt.score}/{total_questions} correct "
                    f"({attempt.score / total_questions:.0%}); topics: {topic_names}."
                ),
                confidence=1.0,
                reason=f"Recorded from submitted quiz attempt {attempt.id}.",
                source_type="quiz_attempt",
                source_id=attempt.id,
            )


def get_analytics(db: Session) -> dict:
    student = db.query(Student).filter(Student.id == LOCAL_STUDENT_ID).first()
    if student is None:
        topics = []
    else:
        topics = (
            db.query(TopicProgress)
            .filter(TopicProgress.student_id == student.id)
            .order_by(TopicProgress.accuracy.asc(), TopicProgress.topic.asc())
            .all()
        )

    topic_results = [
        {
            "topic": topic.topic,
            "correct_answers": topic.correct_answers,
            "total_answers": topic.total_answers,
            "accuracy": round(topic.accuracy * 100),
            "updated_at": topic.updated_at,
        }
        for topic in topics
    ]
    return {
        "topics": topic_results,
        "weak_topics": [
            topic for topic in topic_results
            if topic["accuracy"] < WEAK_TOPIC_THRESHOLD * 100
        ],
        "strong_topics": [
            topic for topic in topic_results
            if topic["accuracy"] >= STRONG_TOPIC_THRESHOLD * 100
        ],
    }


def _recent_topic_accuracy(
    db: Session,
    topic_name: str,
    limit: int = 10,
) -> tuple[float | None, int]:
    recent_answers = (
        db.query(QuizAnswer, QuizQuestion)
        .join(QuizAttempt, QuizAnswer.attempt_id == QuizAttempt.id)
        .join(QuizQuestion, QuizAnswer.question_id == QuizQuestion.id)
        .filter(
            QuizAttempt.submitted.is_(True),
            QuizQuestion.topic == topic_name,
        )
        .order_by(QuizAttempt.submitted_at.desc(), QuizAnswer.id.desc())
        .limit(limit)
        .all()
    )
    if not recent_answers:
        return None, 0
    return (
        sum(answer.is_correct for answer, _ in recent_answers)
        / len(recent_answers),
        len(recent_answers),
    )


def generate_revision_tasks(db: Session) -> list[RevisionTask]:
    student = db.query(Student).filter(Student.id == LOCAL_STUDENT_ID).first()
    if student is None:
        return []

    progress_by_topic = (
        db.query(TopicProgress)
        .filter(TopicProgress.student_id == student.id)
        .order_by(TopicProgress.accuracy.asc())
        .all()
    )
    topic_data = []
    for topic in progress_by_topic:
        recent_accuracy, recent_count = _recent_topic_accuracy(db, topic.topic)
        if (
            topic.accuracy >= STRONG_TOPIC_THRESHOLD
            and (
                recent_accuracy is None
                or recent_accuracy >= STRONG_TOPIC_THRESHOLD
            )
        ):
            continue
        topic_data.append((topic, recent_accuracy, recent_count))

    if not topic_data:
        return []

    memories = retrieve_relevant_memories(
        db,
        context_text=" ".join(topic.topic for topic, _, _ in topic_data),
        limit=max(12, min(32, len(topic_data) + 4)),
    )
    now = datetime.now(timezone.utc)
    new_tasks = []

    explanation_style = next(
        (
            memory.content.partition(":")[2].strip()
            for memory in memories
            if memory.memory_key == "preference:explanation_style"
        ),
        None,
    )
    for topic, recent_accuracy, recent_count in topic_data:
        existing = (
            db.query(RevisionTask)
            .filter(
                RevisionTask.student_id == student.id,
                RevisionTask.topic == topic.topic,
                RevisionTask.completed_at.is_(None),
            )
            .first()
        )
        if existing:
            continue

        effective_accuracy = topic.accuracy
        if recent_accuracy is not None:
            effective_accuracy = 0.4 * topic.accuracy + 0.6 * recent_accuracy

        topic_terms = _memory_terms(topic.topic)
        relevant_memories = [
            memory
            for memory in memories
            if topic.topic.casefold() in memory.content.casefold()
            or bool(topic_terms & _memory_terms(memory.content))
        ]
        misconception = next(
            (
                memory
                for memory in relevant_memories
                if memory.memory_type == "repeated_misconception"
            ),
            None,
        )
        weak_concept = next(
            (
                memory
                for memory in relevant_memories
                if memory.memory_type == "weak_concept"
            ),
            None,
        )
        strong_concept = next(
            (
                memory
                for memory in relevant_memories
                if memory.memory_type == "strong_concept"
            ),
            None,
        )
        goal_match = any(
            memory.memory_type == "learning_goal"
            and bool(topic_terms & _memory_terms(memory.content))
            for memory in memories
        )
        if misconception is not None and misconception.confidence >= 0.7:
            effective_accuracy = min(effective_accuracy, 0.45)

        if effective_accuracy < 0.5:
            priority, days, minutes = "high", 1, 30
        elif effective_accuracy < WEAK_TOPIC_THRESHOLD:
            priority, days, minutes = "medium", 3, 20
        else:
            priority, days, minutes = "low", 7, 15

        if goal_match and priority == "low":
            priority, days, minutes = "medium", 3, 20

        if misconception is not None:
            activity = (
                f"Review the recurring error: {misconception.content} "
                f"Then practice {topic.topic} with a focused quiz."
            )
        elif (
            strong_concept is not None
            and recent_accuracy is not None
            and recent_accuracy < STRONG_TOPIC_THRESHOLD
        ):
            activity = (
                f"You previously showed strength in {topic.topic}, but your last "
                f"{recent_count} answers are at {recent_accuracy:.0%}. "
                "Refresh the concept, then complete a short practice quiz."
            )
        elif weak_concept is not None:
            activity = (
                f"Review {weak_concept.content} Then revisit the lecture notes "
                f"on {topic.topic} and take a targeted practice quiz."
            )
        else:
            activity = (
                f"Review your lecture notes on {topic.topic}, then take a "
                "targeted practice quiz."
            )
        if explanation_style:
            activity += f" Use your preferred {explanation_style} explanation style."

        task = RevisionTask(
            student_id=student.id,
            topic=topic.topic,
            activity=activity,
            priority=priority,
            estimated_minutes=minutes,
            due_date=now + timedelta(days=days),
            source_type="quiz_performance_memory",
            source_id=topic.id,
        )
        db.add(task)
        new_tasks.append(task)

    return new_tasks


def list_revision_tasks(db: Session) -> list[RevisionTask]:
    student = db.query(Student).filter(Student.id == LOCAL_STUDENT_ID).first()
    if student is None:
        return []

    return (
        db.query(RevisionTask)
        .filter(RevisionTask.student_id == student.id)
        .order_by(RevisionTask.completed_at.is_not(None), RevisionTask.due_date)
        .all()
    )
