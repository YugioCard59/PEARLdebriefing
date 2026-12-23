# /* *************************************************
#        MODULE OVERVIEW & IMPORTS
#
#        @note: PEARLS Debriefing Audio & Time-Allocation Skeleton.
#        Provides a secure-coding skeleton for ingesting audio files
#        (such as .mp3, .wav, .m4a, .ogg, .flac) or capturing real-time
#        speech via Voice Activity Detection (VAD) and local Whisper
#        transcription, modeled after `app.py` and `skills_engine.py`.
#
#        Includes 6 structured PEARLS step logic hooks:
#        1. setting_the_scene_step (Prebriefing / Setting the Scene & Ground Rules)
#        2. reactions_step (PEARLS Phase 1: Reactions)
#        3. description_step (PEARLS Phase 2: Description)
#        4. analysis_step (PEARLS Phase 3: Analysis — Blended Self-Assessment,
#           Advocacy-Inquiry, and Directive Teaching)
#        5. summary_application_step (PEARLS Phase 4: Summary & Application)
#        6. pacing_time_allocation_step (Debrief Pacing, Time Allocation &
#           Facilitation Balance)
#
#        Each captured utterance/segment is timestamped and tracked against a
#        configurable required/allocated total time (`allocated_seconds`),
#        which defaults to `None` until you supply a value later and
#        computes elapsed time vs. allocated time (`elapsed - allocated`).
#
#        Security & Clean Coding Practices Applied:
#        - Strict file extension allowlisting, file-size limits,
#          symlink/containment checks (`Path.resolve()` + `is_relative_to()`),
#          and safe subprocess/decoder handling (no shell=True, no arbitrary
#          code execution).
#        - Control-character sanitization (`_sanitize_log_text`) and
#          `html.escape()` for any text rendered into summaries/reports.
#        - Thread/queue-safe audio streaming and clean stream teardown.
#        - Comprehensive `@param`, `@return`, `@raises`, and `@note`
#          comment blocks matching `app.py` and `skills_engine.py`.
# - ************************************************* */
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from skills_engine import (
    NURSING_INITIAL_PROMPT,
    VADAudioTranscriber,
    get_prioritized_input_device,
)

# /* *************************************************
#        MODULE CONSTANTS & SECURITY ALLOWLISTS
#
#        @var ALLOWED_AUDIO_EXTENSIONS (set[str]): Lowercase file
#             extensions permitted when loading pre-recorded audio files.
#             Restricting extensions prevents processing unexpected or
#             disallowed file types.
#        @var MAX_AUDIO_FILE_BYTES (int): Hard byte cap (250 MB) applied
#             before reading or decoding an uploaded/local audio file to
#             guard against memory exhaustion (DoS).
#        @var DEFAULT_TARGET_SAMPLE_RATE (int): Standard 16 kHz mono
#             sample rate expected by Silero VAD and Whisper.
#        @var STOP_DEBRIEF_PATTERN (re.Pattern): Case-insensitive word-
#             boundary pattern matching "stop debrief" or "stop program"
#             so spoken stop cues end live capture cleanly.
#        @var PEARLS_STEP_SPECS (List[Tuple[str, str]]): Ordered list of
#             `(step_key, step_label)` pairs for the 6 PEARLS evaluation
#             steps in this skeleton.
# - ************************************************* */
ALLOWED_AUDIO_EXTENSIONS: set[str] = {
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".flac",
}
MAX_AUDIO_FILE_BYTES: int = 250 * 1024 * 1024  # 250 MB
DEFAULT_TARGET_SAMPLE_RATE: int = 16000
STOP_DEBRIEF_PATTERN = re.compile(
    r"\b(?:stop\s+debrief|stop\s+program)\b",
    re.IGNORECASE,
)
PEARLS_STEP_SPECS: List[Tuple[str, str]] = [
    ("setting_the_scene_step", "Setting the Scene & Ground Rules"),
    ("reactions_step", "Reactions Phase (Emotional Decompression)"),
    ("description_step", "Description Phase (Shared Mental Model)"),
    ("analysis_step", "Analysis Phase (Blended Debriefing Strategies)"),
    ("summary_application_step", "Summary & Application Phase (Clinical Transfer)"),
    ("pacing_time_allocation_step", "Pacing, Time Allocation & Facilitation"),
]


# /* *************************************************
#        TIMESTAMPED UTTERANCE MODEL
#
#        @param timestamp_str (str): Wall-clock or relative timestamp
#               label (e.g., "14:05:12" or "00:01:15").
#        @param elapsed_seconds (float): Seconds elapsed from the start
#               of the debriefing session when this entry was recorded.
#        @param text (str): Transcribed speech text for the utterance.
#        @param pearls_step (Optional[str]): Optional PEARLS step key
#               (e.g., `"reactions_step"`) associated with this utterance
#               once logic is applied.
#        @note: Stores both human-readable timestamps and numeric
#        `elapsed_seconds` so total elapsed time and time-vs-allocation
#        differences can be calculated accurately without parsing strings.
# - ************************************************* */
@dataclass
class TimestampedUtterance:
    """Represents a single transcribed speech segment with elapsed timing."""

    timestamp_str: str
    elapsed_seconds: float
    text: str
    pearls_step: Optional[str] = None


# /* *************************************************
#        PEARLS STEP EVALUATION RESULT MODEL
#
#        @param step_key (str): Identifier matching the PEARLS step method
#               name (e.g., `"setting_the_scene_step"`).
#        @param step_label (str): Human-readable title for the PEARLS step.
#        @param step_order (int): 1-based sequence index (1..6).
#        @param start_elapsed_seconds (Optional[float]): Elapsed seconds
#               at the start of this step evaluation (if recorded).
#        @param end_elapsed_seconds (Optional[float]): Elapsed seconds
#               at the end of this step evaluation (if recorded).
#        @param duration_seconds (float): Time spent executing this step
#               evaluation hook.
#        @param status (str): Evaluation state (e.g., `"PENDING_CUSTOM_LOGIC"`
#               or `"EVALUATED"`).
#        @param notes (Dict[str, Any]): Flexible dictionary to hold
#               step-specific findings once you implement your logic.
# - ************************************************* */
@dataclass
class PearlsStepEvaluationResult:
    """Holds timing and placeholder/custom logic output for one PEARLS step."""

    step_key: str
    step_label: str
    step_order: int
    start_elapsed_seconds: Optional[float] = None
    end_elapsed_seconds: Optional[float] = None
    duration_seconds: float = 0.0
    status: str = "PENDING_CUSTOM_LOGIC"
    notes: Dict[str, Any] = field(default_factory=dict)


# /* *************************************************
#        TIME ALLOCATION & ELAPSED SUMMARY MODEL
#
#        @param session_start_clock (str): Clock timestamp ("HH:MM:SS")
#               when the debriefing session began.
#        @param session_end_clock (str): Clock timestamp ("HH:MM:SS")
#               when the debriefing session ended.
#        @param total_elapsed_seconds (float): Total elapsed duration of
#               the debriefing session in seconds.
#        @param required_allocated_seconds (Optional[float]): Target or
#               required total time in seconds supplied later by the user.
#               `None` until configured.
#        @param elapsed_minus_allocated_seconds (Optional[float]): Result
#               of `total_elapsed_seconds - required_allocated_seconds`
#               when `required_allocated_seconds` is provided. Positive
#               values mean elapsed time exceeded the allocated time;
#               negative values mean time remained under allocation.
#        @param variance_interpretation (str): Clear human-readable note
#               explaining whether the session ran over, under, matched,
#               or has no required/allocated time set yet.
# - ************************************************* */
@dataclass
class TimeTrackingSummary:
    """Tracks total elapsed debriefing time and subtraction against allocated time."""

    session_start_clock: str
    session_end_clock: str
    total_elapsed_seconds: float
    required_allocated_seconds: Optional[float]
    elapsed_minus_allocated_seconds: Optional[float]
    variance_interpretation: str


# /* *************************************************
#        SANITIZE LOG TEXT (SECURITY HELPER)
#
#        @param raw_text (str): Untrusted string from transcript, CLI,
#               or file metadata.
#        @return str: String stripped of ASCII control characters and
#                trimmed of leading/trailing whitespace.
#        @note: Security safeguard mirroring `_sanitize_log_line` in
#        `skills_engine.py` to prevent log injection or terminal
#        escape sequences when printing or saving text.
# - ************************************************* */
def _sanitize_log_text(raw_text: str) -> str:
    """Removes control characters and normalizes whitespace safely."""
    if not isinstance(raw_text, str):
        return ""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw_text).strip()


# /* *************************************************
#        FORMAT SECONDS AS HH:MM:SS
#
#        @param total_seconds (float): Non-negative or signed seconds value.
#        @return str: Formatted duration string such as "00:04:32" or
#                "-00:01:15" when formatting a negative time delta.
#        @note: Converts raw floating-point seconds into readable
#        hour:minute:second strings for timestamps and time-delta reports.
# - ************************************************* */
def format_duration_hms(total_seconds: float) -> str:
    """Formats seconds (positive or negative) as [+-]HH:MM:SS."""
    sign = "-" if total_seconds < 0 else ""
    whole_seconds = int(round(abs(total_seconds)))
    hours, remainder = divmod(whole_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"


# /* *************************************************
#        COMPUTE TIME TRACKING SUMMARY
#
#        @param start_dt (datetime): Session start datetime.
#        @param end_dt (datetime): Session end datetime.
#        @param required_allocated_seconds (Optional[float]): Required or
#               allocated total time in seconds (to be input later; `None`
#               if not yet set). Must be >= 0 when provided.
#        @return TimeTrackingSummary: Computed elapsed time and subtraction
#                against `required_allocated_seconds`.
#        @raises ValueError: If `end_dt < start_dt` or if
#                `required_allocated_seconds` is negative.
#        @note: Computes `total_elapsed_seconds = (end_dt - start_dt).total_seconds()`
#        and, when `required_allocated_seconds` is not `None`, computes:
#        `elapsed_minus_allocated = total_elapsed_seconds - required_allocated_seconds`.
#        Because you will input the required/allocated time later once you
#        learn more, passing `required_allocated_seconds=None` safely
#        records elapsed time first and leaves the subtraction ready.
# - ************************************************* */
def compute_time_tracking_summary(
    start_dt: datetime,
    end_dt: datetime,
    required_allocated_seconds: Optional[float] = None,
) -> TimeTrackingSummary:
    """Calculates total elapsed time and subtracts required/allocated time when set."""
    if end_dt < start_dt:
        raise ValueError("Session end time cannot be earlier than session start time.")

    if required_allocated_seconds is not None:
        if isinstance(required_allocated_seconds, bool) or not isinstance(
            required_allocated_seconds, (int, float)
        ):
            raise ValueError("required_allocated_seconds must be a numeric value or None.")
        if required_allocated_seconds < 0:
            raise ValueError("required_allocated_seconds cannot be negative.")

    total_elapsed = round((end_dt - start_dt).total_seconds(), 3)
    start_clock = start_dt.strftime("%H:%M:%S")
    end_clock = end_dt.strftime("%H:%M:%S")

    if required_allocated_seconds is None:
        return TimeTrackingSummary(
            session_start_clock=start_clock,
            session_end_clock=end_clock,
            total_elapsed_seconds=total_elapsed,
            required_allocated_seconds=None,
            elapsed_minus_allocated_seconds=None,
            variance_interpretation=(
                "Required/allocated time not set yet (None). "
                f"Total elapsed time is {format_duration_hms(total_elapsed)} ({total_elapsed:.1f}s)."
            ),
        )

    allocated_val = float(required_allocated_seconds)
    delta_seconds = round(total_elapsed - allocated_val, 3)

    if delta_seconds > 0:
        interpretation = (
            f"Over allocated time by {format_duration_hms(delta_seconds)} "
            f"(+{delta_seconds:.1f}s: elapsed {total_elapsed:.1f}s - allocated {allocated_val:.1f}s)."
        )
    elif delta_seconds < 0:
        interpretation = (
            f"Under allocated time by {format_duration_hms(abs(delta_seconds))} "
            f"({delta_seconds:.1f}s: elapsed {total_elapsed:.1f}s - allocated {allocated_val:.1f}s)."
        )
    else:
        interpretation = (
            f"Exact match to allocated time ({total_elapsed:.1f}s elapsed vs. {allocated_val:.1f}s allocated)."
        )

    return TimeTrackingSummary(
        session_start_clock=start_clock,
        session_end_clock=end_clock,
        total_elapsed_seconds=total_elapsed,
        required_allocated_seconds=allocated_val,
        elapsed_minus_allocated_seconds=delta_seconds,
        variance_interpretation=interpretation,
    )


# /* *************************************************
#        RESOLVE & VALIDATE SAFE AUDIO FILE PATH
#
#        @param raw_file_path (str | Path): Candidate path to an audio file
#               such as a `.mp3` or `.wav`.
#        @param allowed_root_dir (Optional[Path]): Optional base directory
#               that the audio file must reside within. If `None`, resolves
#               the path directly while still enforcing file, extension,
#               symlink, and size checks.
#        @return Path: Verified, resolved `Path` to the audio file.
#        @raises ValueError: If the path is empty, outside `allowed_root_dir`,
#                uses a disallowed extension, is a broken/unsafe symlink,
#                or exceeds `MAX_AUDIO_FILE_BYTES`.
#        @raises FileNotFoundError: If the file does not exist.
#        @note: Security check preventing path traversal (`../`), unexpected
#        file types, and oversized file reads before audio decoding begins.
# - ************************************************* */
def resolve_safe_audio_file_path(
    raw_file_path: str | Path,
    allowed_root_dir: Optional[Path] = None,
) -> Path:
    """Validates an audio file path safely before opening or decoding."""
    cleaned_str = _sanitize_log_text(str(raw_file_path or "")).strip('"').strip("'")
    if not cleaned_str:
        raise ValueError("Audio file path cannot be empty.")

    candidate = Path(cleaned_str).expanduser()
    resolved_path = candidate.resolve(strict=False)

    if allowed_root_dir is not None:
        resolved_root = allowed_root_dir.resolve()
        if not resolved_path.is_relative_to(resolved_root):
            raise ValueError("Security check failed: audio file is outside the allowed directory.")

    if not resolved_path.exists():
        raise FileNotFoundError(f"Audio file not found: {resolved_path.name}")

    if not resolved_path.is_file():
        raise ValueError("Target audio path is not a regular file.")

    suffix = resolved_path.suffix.lower()
    if suffix not in ALLOWED_AUDIO_EXTENSIONS:
        allowed_sorted = ", ".join(sorted(ALLOWED_AUDIO_EXTENSIONS))
        raise ValueError(
            f"Unsupported audio format '{suffix}'. Allowed formats: {allowed_sorted}."
        )

    file_size = resolved_path.stat().st_size
    if file_size <= 0:
        raise ValueError("Audio file is empty (0 bytes).")
    if file_size > MAX_AUDIO_FILE_BYTES:
        raise ValueError(
            f"Audio file exceeds maximum allowed size ({MAX_AUDIO_FILE_BYTES // (1024 * 1024)} MB)."
        )

    return resolved_path


# /* *************************************************
#        DECODE AUDIO FILE TO 16 KHZ MONO FLOAT32
#
#        @param audio_path (Path): Validated path to an allowed audio file
#               (e.g., `.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`).
#        @param target_sample_rate (int): Desired output sample rate in Hz
#               (default 16000).
#        @return np.ndarray: 1D float32 audio array normalized/resampled to
#                `target_sample_rate`.
#        @raises RuntimeError: If `ffmpeg` is not installed or fails to decode
#                the audio file safely.
#        @note: Uses `subprocess.run(..., shell=False)` with explicit
#        argument list (never shell string interpolation) to decode `.mp3`
#        and other formats into raw 16 kHz mono float32 PCM samples in memory.
# - ************************************************* */
def decode_audio_file_to_float32(
    audio_path: Path,
    target_sample_rate: int = DEFAULT_TARGET_SAMPLE_RATE,
) -> np.ndarray:
    """Decodes an audio file (.mp3, etc.) into a 1D float32 mono NumPy array."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError(
            "Audio decoding requires 'ffmpeg' installed on the system PATH."
        )

    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-loglevel",
        "error",
        "-i",
        str(audio_path),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-ac",
        "1",
        "-ar",
        str(target_sample_rate),
        "-",
    ]

    try:
        completed = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            check=False,
            timeout=120,
        )
    except subprocess.TimeoutExpired as err:
        raise RuntimeError("Audio decoding timed out after 120 seconds.") from err
    except OSError as err:
        raise RuntimeError(f"Failed to execute audio decoder: {err}") from err

    if completed.returncode != 0 or not completed.stdout:
        stderr_clean = _sanitize_log_text(
            completed.stderr.decode("utf-8", errors="replace")
        )
        raise RuntimeError(f"Unable to decode audio file safely ({stderr_clean or 'empty output'}).")

    audio_samples = np.frombuffer(completed.stdout, dtype=np.float32).copy()
    if audio_samples.size == 0:
        raise RuntimeError("Decoded audio stream contained no samples.")

    return audio_samples


# /* *************************************************
#        FILE & REAL-TIME AUDIO TRANSCRIBER WRAPPER
#
#        @param sample_rate (int): Audio sampling rate in Hz (default 16000).
#        @param silence_duration_ms (int): Silence threshold in ms for VAD
#               segmentation during real-time streaming (default 800 ms).
#        @param initial_prompt (Optional[str]): Whisper priming prompt.
#        @param model_size (str): Local Whisper model name (default "base").
#        @param max_buffer_seconds (float): Max buffered speech seconds before
#               forcing a Whisper transcription pass (default 12.0 s).
#        @param debug (bool): Enables diagnostic console logs.
#        @note: Wraps `VADAudioTranscriber` from `skills_engine.py` for
#        continuous real-time microphone/VAD listening, and adds safe file-based
#        transcribing (e.g., `.mp3`) in chunked windows so both live sessions
#        and recorded files produce `TimestampedUtterance` entries.
# - ************************************************* */
class DebriefAudioIngestor:
    """Handles both pre-recorded audio files (.mp3, etc.) and real-time VAD speech."""

    def __init__(
        self,
        sample_rate: int = DEFAULT_TARGET_SAMPLE_RATE,
        silence_duration_ms: int = 800,
        initial_prompt: Optional[str] = NURSING_INITIAL_PROMPT,
        model_size: str = "base",
        max_buffer_seconds: float = 12.0,
        debug: bool = True,
    ) -> None:
        self.sample_rate = sample_rate
        self.silence_duration_ms = silence_duration_ms
        self.initial_prompt = initial_prompt
        self.model_size = model_size
        self.max_buffer_seconds = max_buffer_seconds
        self.debug = debug

        self._live_transcriber: Optional[VADAudioTranscriber] = None
        self._whisper_model: Any = None

    # /* *************************************************
    #        ENSURE WHISPER MODEL LOADED (INTERNAL HELPER)
    #
    #        @return Any: Loaded local Whisper model instance.
    #        @note: Lazily loads Whisper once so file-based transcription can
    #        run without needing an active hardware microphone stream.
    # - ************************************************* */
    def _ensure_whisper_model(self) -> Any:
        """Loads Whisper model lazily for file-based transcription."""
        if self._whisper_model is None:
            import whisper

            if self.debug:
                print(f"⏳ Loading local Whisper model ('{self.model_size}') for file input...")
            self._whisper_model = whisper.load_model(self.model_size)
        return self._whisper_model

    # /* *************************************************
    #        TRANSCRIBE AUDIO FILE WITH TIMESTAMPS
    #
    #        @param raw_file_path (str | Path): Path to an allowed audio
    #               file (such as `.mp3`).
    #        @param chunk_seconds (float): Window size in seconds for
    #               iterating through decoded audio samples (default 15.0 s).
    #        @param allowed_root_dir (Optional[Path]): Optional directory
    #               containment boundary for `raw_file_path`.
    #        @return Tuple[datetime, datetime, List[TimestampedUtterance]]:
    #                `(session_start_dt, session_end_dt, utterances)` with
    #                elapsed timestamps computed from audio position.
    #        @note: Safely validates and decodes the audio file into 16 kHz
    #        mono float32 samples, transcribes segments in bounded windows,
    #        and attaches `timestamp_str` and `elapsed_seconds` to each
    #        `TimestampedUtterance`.
    # - ************************************************* */
    def transcribe_audio_file(
        self,
        raw_file_path: str | Path,
        chunk_seconds: float = 15.0,
        allowed_root_dir: Optional[Path] = None,
    ) -> Tuple[datetime, datetime, List[TimestampedUtterance]]:
        """Validates, decodes, and transcribes an audio file into timestamped utterances."""
        safe_path = resolve_safe_audio_file_path(
            raw_file_path=raw_file_path,
            allowed_root_dir=allowed_root_dir,
        )
        samples = decode_audio_file_to_float32(
            audio_path=safe_path,
            target_sample_rate=self.sample_rate,
        )
        whisper_model = self._ensure_whisper_model()

        start_dt = datetime.now()
        utterances: List[TimestampedUtterance] = []
        samples_per_chunk = max(1, int(self.sample_rate * max(1.0, chunk_seconds)))
        total_samples = len(samples)

        for offset in range(0, total_samples, samples_per_chunk):
            window = samples[offset : offset + samples_per_chunk]
            if window.size == 0:
                continue

            window_end_sec = round(min(total_samples, offset + window.size) / float(self.sample_rate), 3)
            result = whisper_model.transcribe(
                window,
                initial_prompt=self.initial_prompt,
                fp16=False,
                language="en",
                temperature=0.0,
                condition_on_previous_text=False,
            )
            cleaned_text = _sanitize_log_text(
                re.sub(r"\.{2,}", "", str(result.get("text", "")))
            )
            if cleaned_text:
                utterances.append(
                    TimestampedUtterance(
                        timestamp_str=format_duration_hms(window_end_sec),
                        elapsed_seconds=window_end_sec,
                        text=cleaned_text,
                    )
                )

        total_audio_seconds = round(total_samples / float(self.sample_rate), 3)
        end_dt = datetime.fromtimestamp(start_dt.timestamp() + total_audio_seconds)
        return start_dt, end_dt, utterances

    # /* *************************************************
    #        CAPTURE REAL-TIME AUDIO WITH VAD
    #
    #        @return Tuple[datetime, datetime, List[TimestampedUtterance]]:
    #                `(session_start_dt, session_end_dt, utterances)` captured
    #                continuously until a stop phrase is spoken or Ctrl+C is
    #                pressed.
    #        @note: Uses `VADAudioTranscriber` (Silero VAD + RMS fallback +
    #        local Whisper) in the same continuous loop style as
    #        `SkillsAssessmentEngine._collect_speech_transcript` in
    #        `skills_engine.py`, recording wall-clock timestamps and
    #        `elapsed_seconds` for every utterance.
    # - ************************************************* */
    def capture_realtime_vad_speech(
        self,
    ) -> Tuple[datetime, datetime, List[TimestampedUtterance]]:
        """Captures continuous real-time speech via VAD until stop phrase or Ctrl+C."""
        device_idx, device_name = get_prioritized_input_device()
        if self.debug:
            print(f"🎙️ Preparing real-time VAD capture on [{device_name}] (device={device_idx})...")

        self._live_transcriber = VADAudioTranscriber(
            sample_rate=self.sample_rate,
            silence_duration_ms=self.silence_duration_ms,
            initial_prompt=self.initial_prompt,
            model_size=self.model_size,
            max_buffer_seconds=self.max_buffer_seconds,
            debug=self.debug,
        )

        utterances: List[TimestampedUtterance] = []
        start_dt = datetime.now()
        self._live_transcriber.start_stream()

        try:
            while True:
                spoken_text = self._live_transcriber.get_speech_utterance(timeout=0.5)
                now_dt = datetime.now()
                elapsed_sec = round((now_dt - start_dt).total_seconds(), 3)
                clock_str = now_dt.strftime("%H:%M:%S")

                if not spoken_text:
                    continue

                cleaned = _sanitize_log_text(spoken_text)
                if not cleaned:
                    continue

                if STOP_DEBRIEF_PATTERN.search(cleaned):
                    trailing_speech = _sanitize_log_text(
                        STOP_DEBRIEF_PATTERN.sub("", cleaned)
                    )
                    if trailing_speech:
                        utterances.append(
                            TimestampedUtterance(
                                timestamp_str=clock_str,
                                elapsed_seconds=elapsed_sec,
                                text=trailing_speech,
                            )
                        )
                    break

                utterances.append(
                    TimestampedUtterance(
                        timestamp_str=clock_str,
                        elapsed_seconds=elapsed_sec,
                        text=cleaned,
                    )
                )

        except KeyboardInterrupt:
            if self.debug:
                print("\n⚠️ Real-time capture interrupted by user (Ctrl+C).")
        finally:
            final_text = self._live_transcriber.flush_final_speech()
            now_dt = datetime.now()
            elapsed_sec = round((now_dt - start_dt).total_seconds(), 3)
            clock_str = now_dt.strftime("%H:%M:%S")

            if final_text:
                final_cleaned = _sanitize_log_text(
                    STOP_DEBRIEF_PATTERN.sub("", final_text)
                )
                if final_cleaned:
                    utterances.append(
                        TimestampedUtterance(
                            timestamp_str=clock_str,
                            elapsed_seconds=elapsed_sec,
                            text=final_cleaned,
                        )
                    )

            self._live_transcriber.stop_stream()
            end_dt = datetime.now()

        return start_dt, end_dt, utterances


# /* *************************************************
#        PEARLS STEP EVALUATION PIPELINE SKELETON
#
#        @param step_labels (Optional[Dict[str, str]]): Optional mapping
#               overriding human-readable labels for any PEARLS step key.
#        @note: Provides 6 explicit PEARLS step logic hooks:
#        - `setting_the_scene_step`
#        - `reactions_step`
#        - `description_step`
#        - `analysis_step`
#        - `summary_application_step`
#        - `pacing_time_allocation_step`
#        Each step tracks its own elapsed duration and returns a
#        `PearlsStepEvaluationResult` object.
# - ************************************************* */
class PearlsDebriefEvaluationPipeline:
    """Skeleton orchestrator with named PEARLS step hooks and elapsed vs. allocated time."""

    def __init__(self, step_labels: Optional[Dict[str, str]] = None) -> None:
        label_map = dict(PEARLS_STEP_SPECS)
        if isinstance(step_labels, dict):
            for key, custom_label in step_labels.items():
                if key in label_map and isinstance(custom_label, str) and custom_label.strip():
                    label_map[key] = _sanitize_log_text(custom_label)
        self.step_labels: Dict[str, str] = label_map

    # /* *************************************************
    #        SETTING THE SCENE STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata (e.g.,
    #               scenario type, nursing student level, custom config).
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `setting_the_scene_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for setting the scene / prebriefing ground rules here.
    # - ************************************************* */
    def setting_the_scene_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `setting_the_scene_step`."""
        # TODO: Apply your custom logic for setting_the_scene_step here.
        return PearlsStepEvaluationResult(
            step_key="setting_the_scene_step",
            step_label=self.step_labels["setting_the_scene_step"],
            step_order=1,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "setting_the_scene_step",
            },
        )

    # /* *************************************************
    #        REACTIONS STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata.
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `reactions_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for PEARLS Phase 1 (Reactions / emotional decompression) here.
    # - ************************************************* */
    def reactions_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `reactions_step`."""
        # TODO: Apply your custom logic for reactions_step here.
        return PearlsStepEvaluationResult(
            step_key="reactions_step",
            step_label=self.step_labels["reactions_step"],
            step_order=2,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "reactions_step",
            },
        )

    # /* *************************************************
    #        DESCRIPTION STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata.
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `description_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for PEARLS Phase 2 (Description / shared mental model) here.
    # - ************************************************* */
    def description_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `description_step`."""
        # TODO: Apply your custom logic for description_step here.
        return PearlsStepEvaluationResult(
            step_key="description_step",
            step_label=self.step_labels["description_step"],
            step_order=3,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "description_step",
            },
        )

    # /* *************************************************
    #        ANALYSIS STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata.
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `analysis_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for PEARLS Phase 3 (Analysis: self-assessment, advocacy-inquiry,
    #        and directive teaching) here.
    # - ************************************************* */
    def analysis_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `analysis_step`."""
        # TODO: Apply your custom logic for analysis_step here.
        return PearlsStepEvaluationResult(
            step_key="analysis_step",
            step_label=self.step_labels["analysis_step"],
            step_order=4,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "analysis_step",
            },
        )

    # /* *************************************************
    #        SUMMARY & APPLICATION STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata.
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `summary_application_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for PEARLS Phase 4 (Summary & clinical application) here.
    # - ************************************************* */
    def summary_application_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `summary_application_step`."""
        # TODO: Apply your custom logic for summary_application_step here.
        return PearlsStepEvaluationResult(
            step_key="summary_application_step",
            step_label=self.step_labels["summary_application_step"],
            step_order=5,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "summary_application_step",
            },
        )

    # /* *************************************************
    #        PACING & TIME ALLOCATION STEP LOGIC HOOK (PLACEHOLDER)
    #
    #        @param utterances (List[TimestampedUtterance]): Timestamped
    #               utterances captured during the session.
    #        @param context (Dict[str, Any]): Optional metadata.
    #        @return PearlsStepEvaluationResult: Placeholder/custom result for
    #                `pacing_time_allocation_step` including timing metadata.
    #        @note: TODO (Future Logic): Add your custom evaluation logic
    #        for debrief pacing, time allocation, and facilitation here.
    # - ************************************************* */
    def pacing_time_allocation_step(
        self,
        utterances: List[TimestampedUtterance],
        context: Dict[str, Any],
    ) -> PearlsStepEvaluationResult:
        """Placeholder logic hook for `pacing_time_allocation_step`."""
        # TODO: Apply your custom logic for pacing_time_allocation_step here.
        return PearlsStepEvaluationResult(
            step_key="pacing_time_allocation_step",
            step_label=self.step_labels["pacing_time_allocation_step"],
            step_order=6,
            status="PENDING_CUSTOM_LOGIC",
            notes={
                "utterance_count": len(utterances),
                "pearls_step": "pacing_time_allocation_step",
            },
        )

    # /* *************************************************
    #        EXECUTE ALL PEARLS STEPS & TIMING SUMMARY
    #
    #        @param start_dt (datetime): Session start timestamp.
    #        @param end_dt (datetime): Session end timestamp.
    #        @param utterances (List[TimestampedUtterance]): Captured speech.
    #        @param required_allocated_seconds (Optional[float]): Required or
    #               allocated time in seconds (to be input later; `None` by
    #               default).
    #        @param context (Optional[Dict[str, Any]]): Optional session
    #               context dictionary.
    #        @return Dict[str, Any]: Structured skeleton output containing
    #                `timing_summary`, `pearls_steps`, and `utterances`.
    #        @note: Runs each PEARLS step hook in order, measures each
    #        step hook's execution duration, and computes total elapsed
    #        time minus `required_allocated_seconds`.
    # - ************************************************* */
    def run_all_pearls_steps(
        self,
        start_dt: datetime,
        end_dt: datetime,
        utterances: List[TimestampedUtterance],
        required_allocated_seconds: Optional[float] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Runs all PEARLS step hooks and builds the time tracking summary."""
        safe_context = dict(context) if isinstance(context, dict) else {}
        hooks = [
            self.setting_the_scene_step,
            self.reactions_step,
            self.description_step,
            self.analysis_step,
            self.summary_application_step,
            self.pacing_time_allocation_step,
        ]

        step_results: List[Dict[str, Any]] = []
        for hook in hooks:
            step_start = datetime.now()
            step_start_elapsed = round((step_start - start_dt).total_seconds(), 3)
            result = hook(utterances=utterances, context=safe_context)
            step_end = datetime.now()
            step_end_elapsed = round((step_end - start_dt).total_seconds(), 3)
            step_duration = round(max(0.0, (step_end - step_start).total_seconds()), 3)

            result.start_elapsed_seconds = step_start_elapsed
            result.end_elapsed_seconds = step_end_elapsed
            result.duration_seconds = step_duration

            step_results.append({
                "step_order": result.step_order,
                "step_key": _sanitize_log_text(result.step_key),
                "step_label": _sanitize_log_text(result.step_label),
                "start_elapsed_seconds": result.start_elapsed_seconds,
                "end_elapsed_seconds": result.end_elapsed_seconds,
                "duration_seconds": result.duration_seconds,
                "status": _sanitize_log_text(result.status),
                "notes": result.notes,
            })

        timing_summary = compute_time_tracking_summary(
            start_dt=start_dt,
            end_dt=end_dt,
            required_allocated_seconds=required_allocated_seconds,
        )

        return {
            "timing_summary": {
                "session_start_clock": timing_summary.session_start_clock,
                "session_end_clock": timing_summary.session_end_clock,
                "total_elapsed_seconds": timing_summary.total_elapsed_seconds,
                "total_elapsed_hms": format_duration_hms(timing_summary.total_elapsed_seconds),
                "required_allocated_seconds": timing_summary.required_allocated_seconds,
                "elapsed_minus_allocated_seconds": timing_summary.elapsed_minus_allocated_seconds,
                "elapsed_minus_allocated_hms": (
                    format_duration_hms(timing_summary.elapsed_minus_allocated_seconds)
                    if timing_summary.elapsed_minus_allocated_seconds is not None
                    else None
                ),
                "variance_interpretation": timing_summary.variance_interpretation,
            },
            "pearls_steps": step_results,
            "utterances": [
                {
                    "timestamp_str": _sanitize_log_text(u.timestamp_str),
                    "elapsed_seconds": u.elapsed_seconds,
                    "text": _sanitize_log_text(u.text),
                    "pearls_step": _sanitize_log_text(u.pearls_step) if u.pearls_step else None,
                }
                for u in utterances
            ],
        }


# /* *************************************************
#        FORMAT SAFE HTML SUMMARY (OPTIONAL OUTPUT HELPER)
#
#        @param payload (Dict[str, Any]): Output dictionary returned by
#               `PearlsDebriefEvaluationPipeline.run_all_pearls_steps(...)`.
#        @return str: HTML-escaped summary snippet safe for browser display.
#        @note: Escapes all dynamic text via `html.escape()` before embedding
#        into markup, matching the XSS-safe pattern in `skills_engine.py`.
# - ************************************************* */
def format_safe_html_summary(payload: Dict[str, Any]) -> str:
    """Renders an XSS-safe HTML summary of timing and PEARLS steps."""
    timing = payload.get("timing_summary", {})
    steps = payload.get("pearls_steps", [])

    start_clk = html.escape(str(timing.get("session_start_clock", "N/A")))
    end_clk = html.escape(str(timing.get("session_end_clock", "N/A")))
    elapsed_hms = html.escape(str(timing.get("total_elapsed_hms", "00:00:00")))
    variance_txt = html.escape(str(timing.get("variance_interpretation", "N/A")))

    step_items: List[str] = []
    for step in steps:
        step_key = html.escape(str(step.get("step_key", "")))
        step_label = html.escape(str(step.get("step_label", "")))
        step_status = html.escape(str(step.get("status", "")))
        step_dur = html.escape(str(step.get("duration_seconds", 0.0)))
        step_items.append(
            f"<li><strong><code>{step_key}</code> ({step_label}):</strong> "
            f"{step_status} (hook runtime: {step_dur}s)</li>"
        )

    return (
        "<div class='pearls-skeleton-summary'>"
        f"<h3>PEARLS Debriefing Skeleton Summary</h3>"
        f"<p><strong>Start:</strong> {start_clk} | <strong>End:</strong> {end_clk} | "
        f"<strong>Total Elapsed:</strong> {elapsed_hms}</p>"
        f"<p><strong>Time vs. Allocated:</strong> {variance_txt}</p>"
        f"<ul>{''.join(step_items)}</ul>"
        "</div>"
    )


# /* *************************************************
#        EXAMPLE USAGE ENTRY POINT
#
#        @return None
#        @note: Demonstrates how to invoke either real-time VAD speech
#        capture or audio file (.mp3) ingestion, pass an optional
#        `required_allocated_seconds` value (currently `None` until you
#        decide on your target time), and print the JSON skeleton output.
# - ************************************************* */
def main() -> None:
    """Runs a demonstration of the PEARLS step debriefing skeleton."""
    ingestor = DebriefAudioIngestor(
        sample_rate=DEFAULT_TARGET_SAMPLE_RATE,
        silence_duration_ms=800,
        initial_prompt=NURSING_INITIAL_PROMPT,
        model_size="base",
        max_buffer_seconds=12.0,
        debug=True,
    )
    pipeline = PearlsDebriefEvaluationPipeline()

    # Set this later once you determine the required/allocated debrief time in seconds
    # (for example, `required_allocated_seconds: Optional[float] = 1200.0` for 20 minutes).
    required_allocated_seconds: Optional[float] = None

    # Option A: Real-time VAD speech capture (uncomment to run live mic capture):
    # start_dt, end_dt, utterances = ingestor.capture_realtime_vad_speech()

    # Option B: Audio file ingestion (uncomment and pass a valid .mp3 / .wav path):
    # start_dt, end_dt, utterances = ingestor.transcribe_audio_file("sample_debrief.mp3")

    # Default dry-run skeleton execution with no audio hardware required yet:
    start_dt = datetime.now()
    end_dt = datetime.now()
    utterances: List[TimestampedUtterance] = []
    _ = ingestor  # Keep reference clear for when Option A or Option B is enabled.

    output_payload = pipeline.run_all_pearls_steps(
        start_dt=start_dt,
        end_dt=end_dt,
        utterances=utterances,
        required_allocated_seconds=required_allocated_seconds,
        context={"mode": "skeleton_dry_run", "specialty": "general_nursing"},
    )

    print(json.dumps(output_payload, indent=2))


if __name__ == "__main__":
    main()