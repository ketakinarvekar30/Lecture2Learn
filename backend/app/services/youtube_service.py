import re
from urllib.parse import parse_qs, urlparse

from requests import RequestException

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
LANGUAGE_CODE_PATTERN = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$", re.IGNORECASE)
LANGUAGE_ALIASES = {
    "english": "en",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "hindi": "hi",
    "italian": "it",
    "japanese": "ja",
    "korean": "ko",
    "portuguese": "pt",
    "russian": "ru",
    "chinese": "zh",
    "arabic": "ar",
}
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
    "youtu.be",
    "www.youtu.be",
}


class TranscriptUnavailableError(ValueError):
    pass


class TranscriptServiceError(RuntimeError):
    pass


class TranscriptDependencyError(RuntimeError):
    pass


def parse_video_id(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in YOUTUBE_HOSTS:
        raise ValueError("Enter a valid YouTube video URL.")

    if host.endswith("youtu.be"):
        video_id = parsed.path.strip("/").split("/", 1)[0]
    elif parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    else:
        path_parts = [part for part in parsed.path.split("/") if part]
        video_id = ""
        if len(path_parts) >= 2 and path_parts[0] in {
            "embed",
            "shorts",
            "live",
        }:
            video_id = path_parts[1]

    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise ValueError("The YouTube URL does not contain a valid video ID.")
    return video_id


def _format_timestamp(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours:02}:{minutes:02}:{seconds:02}"
    return f"{minutes:02}:{seconds:02}"


def fetch_youtube_transcript(
    url: str,
    preferred_language: str | None = None,
) -> tuple[str, str, str]:
    video_id = parse_video_id(url)
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api._errors import YouTubeTranscriptApiException
    except ModuleNotFoundError as error:
        raise TranscriptDependencyError(
            "YouTube transcript support is not installed."
        ) from error

    try:
        transcripts = list(YouTubeTranscriptApi().list(video_id))
        if not transcripts:
            raise TranscriptUnavailableError(
                "No captions are available for this YouTube video."
            )

        language = (preferred_language or "").strip().lower()
        language_code = LANGUAGE_ALIASES.get(language, language)
        if not LANGUAGE_CODE_PATTERN.fullmatch(language_code):
            language_code = "en"

        def matches_language(transcript, code: str) -> bool:
            candidate = transcript.language_code.lower()
            return candidate == code or candidate.startswith(f"{code}-")

        selected = next(
            (
                transcript for transcript in transcripts
                if matches_language(transcript, language_code)
            ),
            None,
        )
        if selected is None:
            selected = next(
                (
                    transcript for transcript in transcripts
                    if matches_language(transcript, "en")
                ),
                transcripts[0],
            )
        transcript = selected.fetch()
    except YouTubeTranscriptApiException as error:
        raise TranscriptUnavailableError(
            "No accessible English captions were found for this video."
        ) from error
    except RequestException as error:
        raise TranscriptServiceError(
            "The YouTube transcript service could not be reached."
        ) from error

    timestamped_lines = [
        f"[{_format_timestamp(snippet.start)}] {snippet.text.strip()}"
        for snippet in transcript.snippets
        if snippet.text.strip()
    ]
    if not timestamped_lines:
        raise TranscriptUnavailableError(
            "The YouTube video has no readable transcript captions."
        )

    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    return video_id, canonical_url, "\n".join(timestamped_lines)
