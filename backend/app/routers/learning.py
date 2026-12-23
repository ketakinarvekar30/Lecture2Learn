import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.error_responses import ai_http_exception
from app.models import (
    Flashcard,
    Lecture,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizQuestion,
    RevisionTask,
    StudentMemory,
)
from app.schemas import (
    PreferencesUpdate,
    QuizSubmission,
    RevisionTaskUpdate,
)
from app.services.ai_service import (
    AIConfigurationError,
    AIServiceError,
    generate_flashcards,
    generate_quiz_questions,
)
from app.services.learning_service import (
    LOCAL_STUDENT_ID,
    generate_revision_tasks,
    get_analytics,
    get_relevant_memories,
    list_revision_tasks,
    record_quiz_progress,
    upsert_memory,
)
from app.services.pdf_service import chunk_text

router = APIRouter(prefix="/api", tags=["Learning"])
logger = logging.getLogger(__name__)


def _question_options(question: QuizQuestion) -> list[dict[str, str]]:
    return [
        {"key": key, "text": value}
        for key, value in (
            ("A", question.option_a),
            ("B", question.option_b),
            ("C", question.option_c),
            ("D", question.option_d),
        )
    ]


def _public_question(question: QuizQuestion) -> dict:
    return {
        "id": question.id,
        "question": question.question,
        "options": _question_options(question),
        "topic": question.topic,
        "difficulty": question.difficulty,
    }


def _get_quiz_or_404(db: Session, quiz_id: int) -> Quiz:
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return quiz


def _get_lecture_or_404(db: Session, lecture_id: int) -> Lecture:
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if lecture is None:
        raise HTTPException(status_code=404, detail="Lecture not found.")
    return lecture


def _flashcard_response(card: Flashcard) -> dict:
    return {
        "id": card.id,
        "question": card.question,
        "answer": card.answer,
        "topic": card.topic,
        "difficulty": card.difficulty,
        "explanation": card.explanation,
        "lecture_id": card.lecture_id,
    }


def _memory_response(memory: StudentMemory) -> dict:
    return {
        "id": memory.id,
        "type": memory.memory_type,
        "category": memory.memory_type,
        "memory_key": memory.memory_key,
        "content": memory.content,
        "confidence": memory.confidence,
        "reason": memory.reason,
        "source_type": memory.source_type,
        "source_id": memory.source_id,
        "created_at": memory.created_at,
        "updated_at": memory.updated_at,
    }


@router.get("/flashcards")
def get_flashcards(db: Session = Depends(get_db)):
    cards = db.query(Flashcard).order_by(Flashcard.id.desc()).all()
    return [_flashcard_response(card) for card in cards]


@router.get("/lectures/{lecture_id}/flashcards")
def get_lecture_flashcards(lecture_id: int, db: Session = Depends(get_db)):
    _get_lecture_or_404(db, lecture_id)
    cards = (
        db.query(Flashcard)
        .filter(Flashcard.lecture_id == lecture_id)
        .order_by(Flashcard.id.asc())
        .all()
    )
    return [_flashcard_response(card) for card in cards]


@router.post("/lectures/{lecture_id}/flashcards/generate")
async def create_flashcards(lecture_id: int, db: Session = Depends(get_db)):
    lecture = _get_lecture_or_404(db, lecture_id)
    existing_cards = (
        db.query(Flashcard)
        .filter(Flashcard.lecture_id == lecture_id)
        .order_by(Flashcard.id.asc())
        .all()
    )
    if existing_cards:
        return [_flashcard_response(card) for card in existing_cards]

    try:
        memories = get_relevant_memories(
            db,
            context_text=f"{lecture.title}\n{lecture.extracted_text}",
        )
        generated_cards = await run_in_threadpool(
            generate_flashcards,
            chunk_text(lecture.extracted_text),
            memories,
        )
        cards = [
            Flashcard(lecture_id=lecture_id, **card)
            for card in generated_cards
        ]
        db.add_all(cards)
        db.commit()
        for card in cards:
            db.refresh(card)
        return [_flashcard_response(card) for card in cards]
    except (AIConfigurationError, AIServiceError, ValueError) as error:
        db.rollback()
        raise ai_http_exception(error, "Flashcard generation") from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Flashcards could not be saved")
        raise HTTPException(
            status_code=500,
            detail="Flashcards were generated but could not be saved.",
        ) from error


@router.get("/quizzes")
def get_quizzes(db: Session = Depends(get_db)):
    quizzes = db.query(Quiz).order_by(Quiz.id.desc()).all()
    return [
        {
            "id": quiz.id,
            "lecture_id": quiz.lecture_id,
            "title": quiz.title,
            "question_count": (
                db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).count()
            ),
        }
        for quiz in quizzes
    ]


@router.post("/lectures/{lecture_id}/quizzes/generate")
async def create_quiz(lecture_id: int, db: Session = Depends(get_db)):
    lecture = _get_lecture_or_404(db, lecture_id)

    try:
        memories = get_relevant_memories(
            db,
            context_text=f"{lecture.title}\n{lecture.extracted_text}",
        )
        generated_questions = await run_in_threadpool(
            generate_quiz_questions,
            chunk_text(lecture.extracted_text),
            memories,
        )
        quiz = Quiz(
            lecture_id=lecture_id,
            title=f"{lecture.title} quiz",
        )
        db.add(quiz)
        db.flush()

        for item in generated_questions:
            options = item["options"]
            db.add(
                QuizQuestion(
                    quiz_id=quiz.id,
                    question=item["question"],
                    option_a=options["A"],
                    option_b=options["B"],
                    option_c=options["C"],
                    option_d=options["D"],
                    correct_option=item["correct_option"],
                    explanation=item["explanation"],
                    topic=item["topic"],
                    difficulty=item["difficulty"],
                )
            )

        db.commit()
        db.refresh(quiz)
        questions = (
            db.query(QuizQuestion)
            .filter(QuizQuestion.quiz_id == quiz.id)
            .order_by(QuizQuestion.id.asc())
            .all()
        )
        return {
            "id": quiz.id,
            "title": quiz.title,
            "lecture_id": lecture_id,
            "questions": [_public_question(question) for question in questions],
        }
    except (AIConfigurationError, AIServiceError, ValueError) as error:
        db.rollback()
        raise ai_http_exception(error, "Quiz generation") from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Quiz could not be saved")
        raise HTTPException(
            status_code=500,
            detail="The quiz was generated but could not be saved.",
        ) from error


@router.get("/quizzes/{quiz_id}")
def get_quiz(quiz_id: int, db: Session = Depends(get_db)):
    quiz = _get_quiz_or_404(db, quiz_id)
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )
    return {
        "id": quiz.id,
        "title": quiz.title,
        "lecture_id": quiz.lecture_id,
        "questions": [_public_question(question) for question in questions],
    }


@router.post("/quizzes/{quiz_id}/attempts")
def start_quiz_attempt(quiz_id: int, db: Session = Depends(get_db)):
    quiz = _get_quiz_or_404(db, quiz_id)
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )
    if not questions:
        raise HTTPException(status_code=409, detail="This quiz has no questions.")

    attempt = QuizAttempt(
        quiz_id=quiz_id,
        total_questions=len(questions),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return {
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "title": quiz.title,
        "questions": [_public_question(question) for question in questions],
    }


@router.post("/quiz-attempts/{attempt_id}/submit")
def submit_quiz_attempt(
    attempt_id: int,
    submission: QuizSubmission,
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.id == attempt_id)
        .first()
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Quiz attempt not found.")
    if attempt.submitted:
        raise HTTPException(status_code=409, detail="This quiz was already submitted.")

    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == attempt.quiz_id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )
    selections = {}
    for answer in submission.answers:
        if answer.question_id in selections:
            raise HTTPException(
                status_code=422,
                detail="Each quiz question can only be answered once.",
            )
        selections[answer.question_id] = answer.selected_option

    known_question_ids = {question.id for question in questions}
    if not set(selections).issubset(known_question_ids):
        raise HTTPException(
            status_code=422,
            detail="The submission includes a question from another quiz.",
        )

    score = 0
    result_items = []
    for question in questions:
        selected = selections.get(question.id)
        is_correct = selected == question.correct_option
        score += is_correct
        db.add(
            QuizAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_option=selected,
                is_correct=is_correct,
            )
        )
        result_items.append(
            {
                **_public_question(question),
                "selected_option": selected,
                "correct_option": question.correct_option,
                "is_correct": is_correct,
                "explanation": question.explanation,
            }
        )

    attempt.score = score
    attempt.total_questions = len(questions)
    attempt.submitted = True
    attempt.submitted_at = datetime.now(timezone.utc)
    record_quiz_progress(db, attempt, questions, selections)
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Quiz attempt could not be saved")
        raise HTTPException(
            status_code=500,
            detail="The quiz result could not be saved.",
        ) from error

    return {
        "attempt_id": attempt.id,
        "score": score,
        "total_questions": len(questions),
        "percentage": round(score / len(questions) * 100),
        "questions": result_items,
    }


@router.get("/quiz-attempts/{attempt_id}")
def get_quiz_attempt(attempt_id: int, db: Session = Depends(get_db)):
    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.id == attempt_id)
        .first()
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Quiz attempt not found.")
    if not attempt.submitted:
        raise HTTPException(status_code=409, detail="This quiz has not been submitted.")

    answers = (
        db.query(QuizAnswer, QuizQuestion)
        .join(QuizQuestion, QuizAnswer.question_id == QuizQuestion.id)
        .filter(QuizAnswer.attempt_id == attempt.id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )
    return {
        "attempt_id": attempt.id,
        "score": attempt.score,
        "total_questions": attempt.total_questions,
        "percentage": (
            round(attempt.score / attempt.total_questions * 100)
            if attempt.total_questions
            else 0
        ),
        "questions": [
            {
                **_public_question(question),
                "selected_option": answer.selected_option,
                "correct_option": question.correct_option,
                "is_correct": answer.is_correct,
                "explanation": question.explanation,
            }
            for answer, question in answers
        ],
    }


@router.get("/analytics")
def learning_analytics(db: Session = Depends(get_db)):
    return get_analytics(db)


@router.get("/memory")
def get_learning_memory(db: Session = Depends(get_db)):
    memories = (
        db.query(StudentMemory)
        .filter(StudentMemory.student_id == LOCAL_STUDENT_ID)
        .order_by(StudentMemory.updated_at.desc(), StudentMemory.id.desc())
        .all()
    )
    return [_memory_response(item) for item in memories]


@router.put("/memory/preferences")
def update_learning_preferences(
    preferences: PreferencesUpdate,
    db: Session = Depends(get_db),
):
    values = preferences.model_dump(exclude_unset=True)
    for field, value in values.items():
        if value is None:
            continue
        category = (
            "learning_goal" if field == "learning_goal" else "learning_preference"
        )
        label = field.replace("_", " ")
        upsert_memory(
            db,
            memory_key=f"preference:{field}",
            memory_type=category,
            content=f"{label}: {value.strip()}",
            confidence=1.0,
            reason="Set directly by the student in Learning Memory.",
            source_type="user",
        )
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Learning preferences could not be saved")
        raise HTTPException(
            status_code=500,
            detail="Learning preferences could not be saved.",
        ) from error
    return {"message": "Learning preferences saved."}


@router.delete("/memory/{memory_id}")
def delete_learning_memory(memory_id: int, db: Session = Depends(get_db)):
    memory = (
        db.query(StudentMemory)
        .filter(
            StudentMemory.id == memory_id,
            StudentMemory.student_id == LOCAL_STUDENT_ID,
        )
        .first()
    )
    if memory is None:
        raise HTTPException(status_code=404, detail="Learning memory not found.")
    db.delete(memory)
    db.commit()
    return {"message": "Learning memory deleted."}


def _revision_task_response(task: RevisionTask) -> dict:
    return {
        "id": task.id,
        "topic": task.topic,
        "activity": task.activity,
        "priority": task.priority,
        "estimated_minutes": task.estimated_minutes,
        "due_date": task.due_date,
        "completed": task.completed_at is not None,
        "completed_at": task.completed_at,
    }


@router.get("/revision-plan")
def get_revision_plan(db: Session = Depends(get_db)):
    return [_revision_task_response(task) for task in list_revision_tasks(db)]


@router.post("/revision-plan/generate")
def create_revision_plan(db: Session = Depends(get_db)):
    try:
        generate_revision_tasks(db)
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Revision plan could not be generated")
        raise HTTPException(
            status_code=500,
            detail="The revision plan could not be generated.",
        ) from error
    return [_revision_task_response(task) for task in list_revision_tasks(db)]


@router.patch("/revision-plan/{task_id}")
def update_revision_task(
    task_id: int,
    update: RevisionTaskUpdate,
    db: Session = Depends(get_db),
):
    task = (
        db.query(RevisionTask)
        .filter(
            RevisionTask.id == task_id,
            RevisionTask.student_id == LOCAL_STUDENT_ID,
        )
        .first()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Revision task not found.")
    task.completed_at = datetime.now(timezone.utc) if update.completed else None
    db.commit()
    return _revision_task_response(task)
