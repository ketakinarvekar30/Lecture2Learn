import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError


load_dotenv(Path(__file__).resolve().parents[2] / ".env")

DEFAULT_MODEL = "gemini-3.6-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.1-flash-lite"
MAX_AI_CHUNKS = 20
logger = logging.getLogger(__name__)


class AIConfigurationError(RuntimeError):
    pass


class AIServiceError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class AIResponseError(AIServiceError):
    pass


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise AIConfigurationError(
            "AI study generation is unavailable because GEMINI_API_KEY is not configured."
        )

    model_name = (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL).strip()
    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=60_000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        return client, model_name
    except Exception as error:
        raise AIServiceError(
            "The AI provider client could not be initialized."
        ) from error


def _request_content(client, model_name: str, prompt: str, response_schema: dict):
    return client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.3,
        ),
    )


def _generate_json(client, model_name: str, prompt: str, response_schema: dict):
    try:
        response = _request_content(client, model_name, prompt, response_schema)
    except APIError as error:
        fallback_model = os.getenv(
            "GEMINI_FALLBACK_MODEL",
            DEFAULT_FALLBACK_MODEL,
        ).strip()
        if (
            error.code not in (503, 504)
            or not fallback_model
            or fallback_model == model_name
        ):
            raise AIServiceError(
                "The AI provider could not process the request.",
                status_code=error.code,
            ) from error

        logger.warning(
            "Gemini model %s returned HTTP %s; trying fallback model %s",
            model_name,
            error.code,
            fallback_model,
        )
        try:
            response = _request_content(
                client,
                fallback_model,
                prompt,
                response_schema,
            )
        except APIError as fallback_error:
            raise AIServiceError(
                "The AI provider could not process the request.",
                status_code=fallback_error.code,
            ) from fallback_error
        except Exception as fallback_error:
            raise AIServiceError(
                "The AI provider could not be reached."
            ) from fallback_error
    except Exception as error:
        raise AIServiceError("The AI provider could not be reached.") from error

    if not response.text:
        raise AIResponseError("The AI provider returned an empty response.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise AIResponseError(
            "The AI provider returned an invalid response."
        ) from error

    if not isinstance(result, dict):
        raise AIResponseError("The AI provider returned an invalid response shape.")
    return result


def _validate_chunks(chunks: list[str]) -> None:
    if not chunks or any(not chunk.strip() for chunk in chunks):
        raise ValueError("No readable text was found in this PDF.")
    if len(chunks) > MAX_AI_CHUNKS:
        raise ValueError(
            "This lecture is too long to process in one upload. "
            "Please split it into smaller PDFs."
        )


def _format_lecture_sections(chunks: list[str]) -> str:
    return "\n\n".join(
        f"Lecture section {index}:\n{chunk}"
        for index, chunk in enumerate(chunks, start=1)
    )


def _memory_guidance(memories: list[str]) -> str:
    if not memories:
        return ""

    memory_lines = "\n".join(f"- {memory}" for memory in memories)
    return (
        "\nRelevant student learning context:\n"
        "- Adapt explanation style and level to saved learning preferences.\n"
        "- When the lecture supports it, clarify weak concepts and address "
        "repeated misconceptions.\n"
        "- Consider the student's learning goals when choosing emphasis.\n"
        "- Ground factual claims only in the lecture, not in memory.\n"
        f"{memory_lines}\n"
    )


def generate_study_material(chunks: list[str], memories: list[str] | None = None):
    _validate_chunks(chunks)
    client, model_name = _get_client()
    memory_guidance = _memory_guidance(memories or [])
    lecture_text = _format_lecture_sections(chunks)
    response_schema = {
        "type": "OBJECT",
        "properties": {
            "summary": {"type": "STRING"},
            "detailed_notes": {"type": "STRING"},
        },
        "required": ["summary", "detailed_notes"],
    }

    prompt = f"""
You are Lecture2Learn, an expert AI educational tutor.

Analyze the full lecture text below.

Return JSON with exactly these keys:
- summary: A clear, concise explanation of the content.
- detailed_notes: Structured study notes with headings,
  definitions, important concepts and examples.

Rules:
1. Use only information supported by the lecture.
2. Do not invent facts or examples.
3. Explain difficult concepts in simple student-friendly language.
4. Preserve important technical terminology.
5. If information is incomplete, say so.
6. Return valid JSON only.
{memory_guidance}

Lecture text:

{lecture_text}
"""
    result = _generate_json(
        client,
        model_name,
        prompt,
        response_schema,
    )
    summary = result.get("summary")
    detailed_notes = result.get("detailed_notes")
    if (
        not isinstance(summary, str)
        or not summary.strip()
        or not isinstance(detailed_notes, str)
        or not detailed_notes.strip()
    ):
        raise AIResponseError(
            "The AI provider returned incomplete study material."
        )

    return {
        "summary": summary.strip(),
        "detailed_notes": detailed_notes.strip(),
    }


def generate_flashcards(
    chunks: list[str],
    memories: list[str] | None = None,
) -> list[dict[str, str]]:
    _validate_chunks(chunks)
    client, model_name = _get_client()
    memory_guidance = _memory_guidance(memories or [])
    response_schema = {
        "type": "OBJECT",
        "properties": {
            "flashcards": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "question": {"type": "STRING"},
                        "answer": {"type": "STRING"},
                        "topic": {"type": "STRING"},
                        "difficulty": {
                            "type": "STRING",
                            "enum": ["easy", "medium", "hard"],
                        },
                        "explanation": {"type": "STRING"},
                    },
                    "required": [
                        "question",
                        "answer",
                        "topic",
                        "difficulty",
                        "explanation",
                    ],
                },
            }
        },
        "required": ["flashcards"],
    }
    flashcards = []
    prompt = f"""
Create three useful study flashcards for each lecture section below, up to
60 cards total.
Return JSON with one "flashcards" array. Each item must contain a short
question, accurate answer, topic, difficulty (easy, medium, or hard), and
an optional explanation (use an empty string when none is needed).
Use only facts supported by the lecture. Avoid duplicate or trivial questions.
{memory_guidance}
{_format_lecture_sections(chunks)}
"""
    result = _generate_json(client, model_name, prompt, response_schema)
    items = result.get("flashcards")
    if not isinstance(items, list):
        raise AIResponseError("The AI provider returned invalid flashcards.")
    for item in items:
        if not isinstance(item, dict) or not all(
            isinstance(item.get(field), str) and item[field].strip()
            for field in ("question", "answer", "topic")
        ):
            raise AIResponseError(
                "The AI provider returned an incomplete flashcard."
            )
        difficulty = item.get("difficulty", "medium")
        if not isinstance(difficulty, str):
            difficulty = "medium"
        difficulty = difficulty.lower()
        if difficulty not in {"easy", "medium", "hard"}:
            difficulty = "medium"
        explanation = item.get("explanation", "")
        if not isinstance(explanation, str):
            explanation = ""
        flashcards.append(
            {
                "question": item["question"].strip(),
                "answer": item["answer"].strip(),
                "topic": item["topic"].strip()[:255],
                "difficulty": difficulty,
                "explanation": explanation.strip(),
            }
        )

    if not flashcards:
        raise AIResponseError("The AI provider did not generate any flashcards.")
    return flashcards


def generate_quiz_questions(
    chunks: list[str],
    memories: list[str] | None = None,
) -> list[dict[str, object]]:
    _validate_chunks(chunks)
    client, model_name = _get_client()
    memory_guidance = _memory_guidance(memories or [])
    response_schema = {
        "type": "OBJECT",
        "properties": {
            "questions": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "question": {"type": "STRING"},
                        "options": {
                            "type": "OBJECT",
                            "properties": {
                                "A": {"type": "STRING"},
                                "B": {"type": "STRING"},
                                "C": {"type": "STRING"},
                                "D": {"type": "STRING"},
                            },
                            "required": ["A", "B", "C", "D"],
                        },
                        "correct_option": {
                            "type": "STRING",
                            "enum": ["A", "B", "C", "D"],
                        },
                        "explanation": {"type": "STRING"},
                        "topic": {"type": "STRING"},
                        "difficulty": {
                            "type": "STRING",
                            "enum": ["easy", "medium", "hard"],
                        },
                    },
                    "required": [
                        "question",
                        "options",
                        "correct_option",
                        "explanation",
                        "topic",
                        "difficulty",
                    ],
                },
            }
        },
        "required": ["questions"],
    }
    questions = []
    prompt = f"""
Create three multiple-choice questions for each lecture section below, up to
60 questions total.
Each question must have exactly four distinct options labeled A, B, C, and D,
one correct option, a concise explanation, a topic, and difficulty
(easy, medium, or hard). Use only information supported by the lecture.
{memory_guidance}
{_format_lecture_sections(chunks)}
"""
    result = _generate_json(client, model_name, prompt, response_schema)
    items = result.get("questions")
    if not isinstance(items, list):
        raise AIResponseError("The AI provider returned invalid quiz questions.")

    for item in items:
        options = item.get("options") if isinstance(item, dict) else None
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("question"), str)
            or not item["question"].strip()
            or not isinstance(options, dict)
            or any(
                not isinstance(options.get(letter), str)
                or not options[letter].strip()
                for letter in ("A", "B", "C", "D")
            )
            or not isinstance(item.get("correct_option"), str)
            or item["correct_option"] not in {"A", "B", "C", "D"}
            or not isinstance(item.get("explanation"), str)
            or not isinstance(item.get("topic"), str)
            or not item["topic"].strip()
        ):
            raise AIResponseError(
                "The AI provider returned an incomplete quiz question."
            )
        difficulty = item.get("difficulty", "medium")
        if not isinstance(difficulty, str) or difficulty not in {
            "easy",
            "medium",
            "hard",
        }:
            difficulty = "medium"
        questions.append(
            {
                "question": item["question"].strip(),
                "options": {
                    letter: options[letter].strip()
                    for letter in ("A", "B", "C", "D")
                },
                "correct_option": item["correct_option"],
                "explanation": item["explanation"].strip(),
                "topic": item["topic"].strip()[:255],
                "difficulty": difficulty,
            }
        )

    if not questions:
        raise AIResponseError("The AI provider did not generate any quiz questions.")
    return questions
