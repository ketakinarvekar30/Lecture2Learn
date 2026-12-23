import json
import os
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from google.genai.errors import ServerError

from app.database import Base, get_db
from app.models import Lecture
from app.services.ai_service import (
    AIConfigurationError,
    AIResponseError,
    AIServiceError,
    generate_flashcards,
    generate_quiz_questions,
    generate_study_material,
)
from app.services.youtube_service import fetch_youtube_transcript, parse_video_id
from main import app


def make_pdf(text: str = "Lecture pipeline test") -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream.set_data(
        f"BT /F1 12 Tf 72 220 Td ({escaped_text}) Tj ET".encode("ascii")
    )
    page[NameObject("/Contents")] = writer._add_object(stream)

    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class UploadPipelineTests(unittest.TestCase):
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
            filename="course.pdf",
            title="Course",
            page_count=1,
            extracted_text="A lecture on algebra and calculus.",
            summary="Course summary",
            detailed_notes="Course notes",
        )
        session.add(lecture)
        session.commit()
        session.refresh(lecture)
        lecture_id = lecture.id
        session.close()
        return lecture_id

    def test_health_and_lecture_routes(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(
            self.client.get("/health").json(),
            {"status": "healthy"},
        )

        generated_material = {
            "summary": "A concise summary.",
            "detailed_notes": "Important definitions and concepts.",
        }
        with patch(
            "app.routers.upload.generate_study_material",
            return_value=generated_material,
        ):
            response = self.client.post(
                "/api/lectures/upload",
                files={
                    "file": (
                        "lecture.pdf",
                        make_pdf(),
                        "application/pdf",
                    )
                },
            )

        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved["summary"], generated_material["summary"])
        self.assertEqual(saved["pages"], 1)
        self.assertEqual(len(self.client.get("/api/lectures/").json()), 1)
        self.assertEqual(
            self.client.get(f"/api/lectures/{saved['id']}").json()[
                "detailed_notes"
            ],
            generated_material["detailed_notes"],
        )

    def test_rejects_invalid_unreadable_and_oversized_uploads(self):
        invalid = self.client.post(
            "/api/lectures/upload",
            files={"file": ("notes.txt", b"not a PDF")},
        )
        self.assertEqual(invalid.status_code, 400)

        unreadable = self.client.post(
            "/api/lectures/upload",
            files={"file": ("broken.pdf", b"%PDF-not-a-real-document")},
        )
        self.assertEqual(unreadable.status_code, 400)

        empty_text = self.client.post(
            "/api/lectures/upload",
            files={
                "file": (
                    "scanned.pdf",
                    make_pdf(""),
                    "application/pdf",
                )
            },
        )
        self.assertEqual(empty_text.status_code, 400)
        self.assertIn("scanned PDF", empty_text.json()["detail"])

        oversized = self.client.post(
            "/api/lectures/upload",
            files={
                "file": (
                    "large.pdf",
                    b"%PDF-" + b"x" * (10 * 1024 * 1024),
                    "application/pdf",
                )
            },
        )
        self.assertEqual(oversized.status_code, 413)

    def test_ai_configuration_and_provider_failures_are_user_facing(self):
        with patch(
            "app.routers.upload.generate_study_material",
            side_effect=AIConfigurationError("missing config"),
        ):
            missing_config = self.client.post(
                "/api/lectures/upload",
                files={"file": ("lecture.pdf", make_pdf())},
            )
        self.assertEqual(missing_config.status_code, 503)
        self.assertIn("GEMINI_API_KEY", missing_config.json()["detail"])

        with patch(
            "app.routers.upload.generate_study_material",
            side_effect=AIServiceError("provider failure", status_code=429),
        ):
            provider_failure = self.client.post(
                "/api/lectures/upload",
                files={"file": ("lecture.pdf", make_pdf())},
            )
        self.assertEqual(provider_failure.status_code, 502)
        self.assertIn("temporarily busy", provider_failure.json()["detail"])

        with patch(
            "app.routers.upload.generate_study_material",
            side_effect=AIServiceError("provider unavailable", status_code=503),
        ):
            provider_unavailable = self.client.post(
                "/api/lectures/upload",
                files={"file": ("lecture.pdf", make_pdf())},
            )
        self.assertEqual(provider_unavailable.status_code, 503)
        self.assertIn("high demand", provider_unavailable.json()["detail"])
        self.assertIn("try again shortly", provider_unavailable.json()["detail"])

        with patch(
            "app.routers.upload.generate_study_material",
            side_effect=AIServiceError("provider timeout", status_code=504),
        ):
            provider_timeout = self.client.post(
                "/api/lectures/upload",
                files={"file": ("lecture.pdf", make_pdf())},
            )
        self.assertEqual(provider_timeout.status_code, 504)
        self.assertIn("timed out", provider_timeout.json()["detail"])

        self.assertEqual(self.client.get("/api/lectures/").json(), [])

    def test_missing_api_key_does_not_prevent_app_startup(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaises(AIConfigurationError):
                generate_study_material(["A verified text chunk."])

    def test_ai_response_is_parsed_and_validated_without_network(self):
        response_text = json.dumps(
            {
                "summary": "A concise summary.",
                "detailed_notes": "Structured notes.",
            }
        )
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": ""},
        ):
            with patch("app.services.ai_service.genai.Client") as client_factory:
                client_factory.return_value.models.generate_content.return_value.text = (
                    response_text
                )
                result = generate_study_material(
                    ["A verified text chunk.", "Another verified lecture section."]
                )

        self.assertEqual(result["summary"], "A concise summary.")
        self.assertEqual(result["detailed_notes"], "Structured notes.")
        client_factory.assert_called_once()
        self.assertEqual(client_factory.call_args.kwargs["api_key"], "test-key")
        http_options = client_factory.call_args.kwargs["http_options"]
        self.assertEqual(http_options.timeout, 60_000)
        self.assertEqual(http_options.retry_options.attempts, 1)
        self.assertEqual(
            client_factory.return_value.models.generate_content.call_args.kwargs[
                "model"
            ],
            "gemini-3.6-flash",
        )
        generate_content = client_factory.return_value.models.generate_content
        generate_content.assert_called_once()
        prompt = generate_content.call_args.kwargs["contents"]
        self.assertIn("A verified text chunk.", prompt)
        self.assertIn("Another verified lecture section.", prompt)

    def test_ai_generation_falls_back_once_when_primary_model_returns_503(self):
        response_text = json.dumps(
            {
                "summary": "A concise summary.",
                "detailed_notes": "Structured notes.",
            }
        )
        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "test-key",
                "GEMINI_MODEL": "gemini-3.6-flash",
                "GEMINI_FALLBACK_MODEL": "gemini-3.1-flash-lite",
            },
        ):
            with patch("app.services.ai_service.genai.Client") as client_factory:
                generate_content = (
                    client_factory.return_value.models.generate_content
                )
                generate_content.side_effect = [
                    ServerError(503, {"error": {"code": 503}}),
                    SimpleNamespace(text=response_text),
                ]
                result = generate_study_material(["A verified text chunk."])

        self.assertEqual(result["summary"], "A concise summary.")
        self.assertEqual(
            [
                call.kwargs["model"]
                for call in generate_content.call_args_list
            ],
            ["gemini-3.6-flash", "gemini-3.1-flash-lite"],
        )

    def test_flashcard_and_quiz_generation_validate_structured_output(self):
        flashcard_response = json.dumps(
            {
                "flashcards": [
                    {
                        "question": "What is a variable?",
                        "answer": "A named value.",
                        "topic": "Algebra",
                        "difficulty": "easy",
                        "explanation": "",
                    }
                ]
            }
        )
        quiz_response = json.dumps(
            {
                "questions": [
                    {
                        "question": "Which symbol is used for addition?",
                        "options": {
                            "A": "+",
                            "B": "-",
                            "C": "×",
                            "D": "÷",
                        },
                        "correct_option": "A",
                        "explanation": "The plus sign indicates addition.",
                        "topic": "Arithmetic",
                        "difficulty": "easy",
                    }
                ]
            }
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("app.services.ai_service.genai.Client") as client_factory:
                client_factory.return_value.models.generate_content.side_effect = [
                    SimpleNamespace(text=flashcard_response),
                    SimpleNamespace(text=quiz_response),
                ]
                flashcards = generate_flashcards(
                    ["Text about algebra.", "More algebra details."]
                )
                questions = generate_quiz_questions(
                    ["Text about arithmetic.", "More arithmetic details."]
                )

        self.assertEqual(flashcards[0]["topic"], "Algebra")
        self.assertEqual(questions[0]["correct_option"], "A")
        self.assertEqual(
            client_factory.return_value.models.generate_content.call_count,
            2,
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("app.services.ai_service.genai.Client") as client_factory:
                client_factory.return_value.models.generate_content.return_value.text = (
                    '{"flashcards":[]}'
                )
                with self.assertRaises(AIResponseError):
                    generate_flashcards(["Text about algebra."])

    def test_flashcards_are_persisted_and_returned(self):
        lecture_id = self.create_lecture()
        generated = [
            {
                "question": "What is a variable?",
                "answer": "A named value.",
                "topic": "Algebra",
                "difficulty": "easy",
                "explanation": "Variables represent values.",
            }
        ]
        with patch(
            "app.routers.learning.generate_flashcards",
            return_value=generated,
        ) as generator:
            response = self.client.post(
                f"/api/lectures/{lecture_id}/flashcards/generate"
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(
                self.client.post(
                    f"/api/lectures/{lecture_id}/flashcards/generate"
                ).json(),
                response.json(),
            )

        self.assertEqual(generator.call_count, 1)
        self.assertEqual(
            self.client.get(f"/api/lectures/{lecture_id}/flashcards").json(),
            response.json(),
        )

    def test_quiz_hides_answers_until_submit_and_updates_analytics(self):
        lecture_id = self.create_lecture()
        generated = [
            {
                "question": "Which symbol represents an unknown?",
                "options": {"A": "=", "B": "x", "C": "+", "D": "÷"},
                "correct_option": "B",
                "explanation": "x is commonly used for an unknown.",
                "topic": "Algebra",
                "difficulty": "easy",
            },
            {
                "question": "What is the derivative of x squared?",
                "options": {"A": "2x", "B": "x", "C": "2", "D": "x squared"},
                "correct_option": "A",
                "explanation": "Apply the power rule.",
                "topic": "Calculus",
                "difficulty": "medium",
            },
        ]
        with patch(
            "app.routers.learning.generate_quiz_questions",
            return_value=generated,
        ):
            generated_quiz = self.client.post(
                f"/api/lectures/{lecture_id}/quizzes/generate"
            )
        self.assertEqual(generated_quiz.status_code, 200, generated_quiz.text)
        quiz = generated_quiz.json()
        self.assertTrue(
            all("correct_option" not in question for question in quiz["questions"])
        )
        quiz_id = quiz["id"]

        started = self.client.post(f"/api/quizzes/{quiz_id}/attempts")
        self.assertEqual(started.status_code, 200, started.text)
        attempt = started.json()
        self.assertTrue(
            all("correct_option" not in question for question in attempt["questions"])
        )
        answers = [
            {"question_id": question["id"], "selected_option": "A"}
            for question in attempt["questions"]
        ]
        submitted = self.client.post(
            f"/api/quiz-attempts/{attempt['attempt_id']}/submit",
            json={"answers": answers},
        )
        self.assertEqual(submitted.status_code, 200, submitted.text)
        result = submitted.json()
        self.assertEqual((result["score"], result["total_questions"]), (1, 2))
        self.assertTrue(
            all("correct_option" in question for question in result["questions"])
        )
        self.assertEqual(
            self.client.get(
                f"/api/quiz-attempts/{attempt['attempt_id']}"
            ).json()["score"],
            1,
        )
        self.assertEqual(
            self.client.post(
                f"/api/quiz-attempts/{attempt['attempt_id']}/submit",
                json={"answers": answers},
            ).status_code,
            409,
        )

        analytics = self.client.get("/api/analytics").json()
        percentages = {topic["topic"]: topic["accuracy"] for topic in analytics["topics"]}
        self.assertEqual(percentages, {"Algebra": 0, "Calculus": 100})
        self.assertEqual(analytics["weak_topics"][0]["topic"], "Algebra")
        memories = self.client.get("/api/memory").json()
        self.assertEqual(
            {memory["category"] for memory in memories},
            {"weak_concept", "strong_concept", "progress_update"},
        )

        plan = self.client.post("/api/revision-plan/generate")
        self.assertEqual(plan.status_code, 200, plan.text)
        self.assertEqual(len(plan.json()), 1)
        task = plan.json()[0]
        self.assertEqual(task["topic"], "Algebra")
        completed = self.client.patch(
            f"/api/revision-plan/{task['id']}",
            json={"completed": True},
        )
        self.assertTrue(completed.json()["completed"])

    def test_preferences_can_be_viewed_and_deleted(self):
        blank_preference = self.client.put(
            "/api/memory/preferences",
            json={"explanation_style": "   "},
        )
        self.assertEqual(blank_preference.status_code, 422)

        saved = self.client.put(
            "/api/memory/preferences",
            json={
                "explanation_style": "step by step",
                "preferred_language": "English",
            },
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        memories = self.client.get("/api/memory").json()
        self.assertEqual(len(memories), 2)
        deleted = self.client.delete(f"/api/memory/{memories[0]['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(len(self.client.get("/api/memory").json()), 1)

    def test_youtube_transcripts_preserve_timestamps_and_persist(self):
        transcript_response = SimpleNamespace(
            snippets=[
                SimpleNamespace(start=2.8, text="First caption"),
                SimpleNamespace(start=68, text="Second caption"),
            ]
        )
        selected_transcript = SimpleNamespace(
            language_code="fr",
            fetch=lambda: transcript_response,
        )
        english_transcript = SimpleNamespace(
            language_code="en",
            fetch=lambda: SimpleNamespace(
                snippets=[SimpleNamespace(start=0, text="English caption")]
            ),
        )
        with patch("youtube_transcript_api.YouTubeTranscriptApi") as transcript_api:
            transcript_api.return_value.list.return_value = [
                english_transcript,
                selected_transcript,
            ]
            video_id, canonical_url, transcript_text = fetch_youtube_transcript(
                "https://youtu.be/abcdefghijk",
                "French",
            )
        self.assertEqual(video_id, "abcdefghijk")
        self.assertEqual(
            canonical_url,
            "https://www.youtube.com/watch?v=abcdefghijk",
        )
        self.assertIn("[00:02] First caption", transcript_text)
        self.assertIn("[01:08] Second caption", transcript_text)
        self.assertNotIn("English caption", transcript_text)

        self.assertEqual(
            parse_video_id("https://youtu.be/abcdefghijk?t=10"),
            "abcdefghijk",
        )
        self.assertEqual(
            parse_video_id("https://www.youtube.com/watch?v=abcdefghijk"),
            "abcdefghijk",
        )
        with self.assertRaises(ValueError):
            parse_video_id("https://attacker.example/watch?v=abcdefghijk")

        timestamped_transcript = "[00:03] First caption\n[00:08] Second caption"
        generated_material = {
            "summary": "Transcript summary",
            "detailed_notes": "Transcript notes",
        }
        with patch(
            "app.routers.youtube.fetch_youtube_transcript",
            return_value=(
                "abcdefghijk",
                "https://www.youtube.com/watch?v=abcdefghijk",
                timestamped_transcript,
            ),
        ), patch(
            "app.routers.youtube.generate_study_material",
            return_value=generated_material,
        ) as generator:
            response = self.client.post(
                "/api/youtube/process",
                json={"url": "https://youtu.be/abcdefghijk"},
            )

        self.assertEqual(response.status_code, 200, response.text)
        lecture = response.json()
        self.assertEqual(lecture["source_type"], "youtube")
        self.assertEqual(lecture["pages"], 0)
        saved = self.client.get(f"/api/lectures/{lecture['id']}").json()
        self.assertIn("[00:03]", saved["extracted_text"])
        self.assertEqual(generator.call_count, 1)

        with patch(
            "app.routers.youtube.fetch_youtube_transcript",
            return_value=(
                "abcdefghijk",
                "https://www.youtube.com/watch?v=abcdefghijk",
                timestamped_transcript,
            ),
        ), patch("app.routers.youtube.generate_study_material") as second_generation:
            duplicate = self.client.post(
                "/api/youtube/process",
                json={"url": "https://youtu.be/abcdefghijk"},
            )
        self.assertEqual(duplicate.status_code, 200)
        second_generation.assert_not_called()

    def test_youtube_without_captions_returns_clear_error(self):
        from app.services.youtube_service import TranscriptUnavailableError

        with patch(
            "app.routers.youtube.fetch_youtube_transcript",
            side_effect=TranscriptUnavailableError("No captions available."),
        ):
            response = self.client.post(
                "/api/youtube/process",
                json={"url": "https://youtu.be/abcdefghijk"},
            )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "No captions available.")


if __name__ == "__main__":
    unittest.main()
