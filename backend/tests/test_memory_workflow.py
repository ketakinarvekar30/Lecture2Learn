import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models import Lecture, StudentMemory
from app.services.ai_service import generate_study_material
from app.services.learning_service import (
    get_relevant_memories,
    retrieve_relevant_memories,
    upsert_memory,
)
from main import app


class MemoryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)

        def override_get_db():
            session = self.session_factory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def create_lecture(self):
        session = self.session_factory()
        lecture = Lecture(
            filename="lecture.pdf",
            title="Linear equations",
            page_count=1,
            extracted_text="An introduction to solving linear equations.",
            summary="Linear equations",
            detailed_notes="Isolate the variable using inverse operations.",
        )
        session.add(lecture)
        session.commit()
        session.refresh(lecture)
        lecture_id = lecture.id
        session.close()
        return lecture_id

    def test_memory_upsert_creates_retrieves_and_updates_without_duplicates(self):
        session = self.session_factory()
        memory = upsert_memory(
            session,
            memory_key="topic:linear-equations",
            memory_type="weak_concept",
            content="Linear equations: 1 of 4 answers correct (25%).",
            confidence=0.7,
            reason="Based on submitted quiz answers.",
            source_type="quiz_attempt",
            source_id=4,
        )
        session.commit()
        memory_id = memory.id
        created_at = memory.created_at

        updated = upsert_memory(
            session,
            memory_key="topic:linear-equations",
            memory_type="strong_concept",
            content="Linear equations: 8 of 10 answers correct (80%).",
            confidence=0.9,
            reason="Updated after later quiz answers.",
            source_type="quiz_attempt",
            source_id=9,
        )
        session.commit()
        session.refresh(updated)

        self.assertEqual(updated.id, memory_id)
        self.assertEqual(updated.memory_type, "strong_concept")
        self.assertEqual(updated.confidence, 0.9)
        self.assertEqual(updated.source_id, 9)
        self.assertEqual(updated.created_at, created_at)
        self.assertIsNotNone(updated.updated_at)
        self.assertEqual(
            session.query(StudentMemory)
            .filter(StudentMemory.memory_key == "topic:linear-equations")
            .count(),
            1,
        )

        upsert_memory(
            session,
            memory_key="topic:chemistry",
            memory_type="weak_concept",
            content="Chemical reactions need more practice.",
            confidence=0.8,
            reason="Recent quiz answers showed difficulty with reactions.",
            source_type="quiz_attempt",
            source_id=5,
        )
        preference = upsert_memory(
            session,
            memory_key="preference:explanation_style",
            memory_type="learning_preference",
            content="explanation style: step by step",
            confidence=1.0,
            reason="Set directly by the student.",
            source_type="user",
        )
        session.commit()

        retrieved = retrieve_relevant_memories(session, "linear equations")
        retrieved_ids = {item.id for item in retrieved}
        self.assertIn(memory_id, retrieved_ids)
        self.assertIn(preference.id, retrieved_ids)
        self.assertNotIn(
            "topic:chemistry",
            {item.memory_key for item in retrieved},
        )
        session.close()

    def test_memory_preferences_can_be_created_and_deleted_via_api(self):
        saved = self.client.put(
            "/api/memory/preferences",
            json={"learning_goal": "Understand linear equations"},
        )
        self.assertEqual(saved.status_code, 200, saved.text)

        memories = self.client.get("/api/memory").json()
        self.assertEqual(len(memories), 1)
        memory = memories[0]
        self.assertEqual(memory["category"], "learning_goal")
        self.assertEqual(memory["source_type"], "user")
        self.assertEqual(memory["confidence"], 1.0)
        self.assertTrue(memory["reason"])
        self.assertTrue(memory["created_at"])
        self.assertTrue(memory["updated_at"])

        deleted = self.client.delete(f"/api/memory/{memory['id']}")
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(self.client.get("/api/memory").json(), [])

    def test_retrieved_memory_personalizes_ai_and_flashcard_generation(self):
        session = self.session_factory()
        upsert_memory(
            session,
            memory_key="topic:linear-equations",
            memory_type="weak_concept",
            content="Linear equations need more practice.",
            confidence=0.8,
            reason="Recent quiz answers showed difficulty isolating variables.",
            source_type="quiz_attempt",
            source_id=2,
        )
        session.commit()

        memories = get_relevant_memories(session, "linear equations")
        self.assertTrue(any("Linear equations need more practice" in item for item in memories))

        response_text = json.dumps(
            {
                "summary": "A concise summary.",
                "detailed_notes": "Structured notes.",
            }
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("app.services.ai_service.genai.Client") as client_factory:
                client_factory.return_value.models.generate_content.return_value.text = (
                    response_text
                )
                generate_study_material(
                    ["Linear equations use inverse operations."],
                    memories,
                )
        prompt = (
            client_factory.return_value.models.generate_content.call_args.kwargs[
                "contents"
            ]
        )
        self.assertIn("Linear equations need more practice", prompt)
        self.assertIn("Recent quiz answers showed difficulty", prompt)
        self.assertIn("clarify weak concepts", prompt)
        self.assertIn("Ground factual claims only in the lecture", prompt)

        session.close()
        lecture_id = self.create_lecture()
        generated_cards = [
            {
                "question": "How do you isolate a variable?",
                "answer": "Use inverse operations.",
                "topic": "Linear equations",
                "difficulty": "easy",
                "explanation": "Undo operations in reverse order.",
            }
        ]
        with patch(
            "app.routers.learning.generate_flashcards",
            return_value=generated_cards,
        ) as generator:
            response = self.client.post(
                f"/api/lectures/{lecture_id}/flashcards/generate"
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(
            any(
                "Linear equations need more practice" in item
                for item in generator.call_args.args[1]
            )
        )

    def test_repeated_wrong_answers_create_misconception_and_revision_task(self):
        lecture_id = self.create_lecture()
        generated_questions = [
            {
                "question": "How should unlike terms be handled?",
                "options": {
                    "A": "Combine unlike terms",
                    "B": "Keep unlike terms separate",
                    "C": "Remove both terms",
                    "D": "Change their signs",
                },
                "correct_option": "B",
                "explanation": "Unlike terms have different variables and cannot be combined.",
                "topic": "Algebra",
                "difficulty": "easy",
            },
            {
                "question": "What is the first step with unlike terms?",
                "options": {
                    "A": "Combine unlike terms",
                    "B": "Keep unlike terms separate",
                    "C": "Remove both terms",
                    "D": "Change their signs",
                },
                "correct_option": "B",
                "explanation": "Only like terms can be combined.",
                "topic": "Algebra",
                "difficulty": "medium",
            },
        ]
        with patch(
            "app.routers.learning.generate_quiz_questions",
            return_value=generated_questions,
        ):
            quiz_response = self.client.post(
                f"/api/lectures/{lecture_id}/quizzes/generate"
            )
        self.assertEqual(quiz_response.status_code, 200, quiz_response.text)
        quiz_id = quiz_response.json()["id"]

        attempt = self.client.post(f"/api/quizzes/{quiz_id}/attempts").json()
        wrong_answers = [
            {"question_id": item["id"], "selected_option": "A"}
            for item in attempt["questions"]
        ]
        submitted = self.client.post(
            f"/api/quiz-attempts/{attempt['attempt_id']}/submit",
            json={"answers": wrong_answers},
        )
        self.assertEqual(submitted.status_code, 200, submitted.text)

        memories = self.client.get("/api/memory").json()
        misconception = next(
            item
            for item in memories
            if item["category"] == "repeated_misconception"
        )
        self.assertIn("Combine unlike terms", misconception["content"])
        self.assertIn("cannot be combined", misconception["reason"])
        self.assertEqual(misconception["source_type"], "quiz_attempt")

        plan = self.client.post("/api/revision-plan/generate")
        self.assertEqual(plan.status_code, 200, plan.text)
        self.assertIn("recurring error", plan.json()[0]["activity"])

        for _ in range(4):
            improved_attempt = self.client.post(
                f"/api/quizzes/{quiz_id}/attempts"
            ).json()
            correct_answers = [
                {"question_id": item["id"], "selected_option": "B"}
                for item in improved_attempt["questions"]
            ]
            response = self.client.post(
                f"/api/quiz-attempts/{improved_attempt['attempt_id']}/submit",
                json={"answers": correct_answers},
            )
            self.assertEqual(response.status_code, 200, response.text)

        updated_memories = self.client.get("/api/memory").json()
        algebra_progress = next(
            item
            for item in updated_memories
            if item["memory_key"].startswith("topic:")
        )
        self.assertEqual(algebra_progress["category"], "strong_concept")
        self.assertIn("8 of 10 answers correct", algebra_progress["content"])


if __name__ == "__main__":
    unittest.main()
