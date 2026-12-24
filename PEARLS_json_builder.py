# /* *************************************************
#        MODULE OVERVIEW & IMPORTS
#
#        @note: PEARLS Debriefing JSON Skeleton Builder
#        (`PEARLS_json_builder.py`).
#        Generates a clean, generic PEARLS JSON evaluation skeleton or
#        loads a user-edited `.py` template file directly on the command
#        line, writing numbered output files (`json_scenario1.json`,
#        `json_scenario2.json`, ...) into `PEARLS_jsons/` based on
#        existing files there.
#
#        Security & Clean Coding Safeguards:
#        - Validates `PEARLS_jsons/` directory containment and rejects
#          symlinks escaping the working directory (`Path.resolve()` +
#          `is_relative_to()`).
#        - Validates template `.py` file paths, file size, and extension,
#          and loads template constants safely via `importlib.util`.
#        - Enforces strict `json_scenario<N>.json` naming (`N >= 1`) and
#          performs atomic writes via temp file + `os.fsync()` +
#          `os.replace()`.
#        - Sanitizes string inputs to remove ASCII control characters.
# - ************************************************* */
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

# /* *************************************************
#        MODULE CONSTANTS & DEFAULT SKELETON TITLE
#
#        @var PEARLS_JSONS_DIR_NAME (str): Subfolder name ("PEARLS_jsons")
#             where numbered PEARLS scenario JSON files are stored.
#        @var SCENARIO_FILE_PREFIX (str): Prefix for generated JSON
#             filenames ("json_scenario").
#        @var SCENARIO_FILENAME_PATTERN (re.Pattern): Matches existing
#             scenario filenames such as `json_scenario1.json` or
#             `json_scenario12.json` to determine the next number `#`.
#        @var MAX_TEMPLATE_BYTES (int): Safety cap (1 MB) for `.py`
#             template files passed into the builder.
#        @var DEFAULT_DEBRIEF_TITLE (str): Default title for the generic
#             PEARLS evaluation JSON skeleton.
# - ************************************************* */
PEARLS_JSONS_DIR_NAME = "PEARLS_jsons"
SCENARIO_FILE_PREFIX = "json_scenario"
SCENARIO_FILENAME_PATTERN = re.compile(r"^json_scenario([1-9]\d*)\.json$", re.IGNORECASE)
MAX_TEMPLATE_BYTES = 1024 * 1024  # 1 MB
DEFAULT_DEBRIEF_TITLE = (
    "SIM Scenario [Insert Scenario Description] Debrief Evaluator using PEARLS"
)


# /* *************************************************
#        SANITIZE STRING VALUE (SECURITY HELPER)
#
#        @param raw_value (Any): Untrusted string or value to clean.
#        @return str: String stripped of ASCII control characters and
#                surrounding whitespace.
# - ************************************************* */
def _sanitize_text(raw_value: Any) -> str:
    if raw_value is None:
        return ""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(raw_value)).strip()


# /* *************************************************
#        NORMALIZE KEYWORD LEVELS (INTERNAL HELPER)
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional mapping
#               of keyword levels (e.g., `{"L1": ["safe space"], "L2": []}`
#               or just `{"L1": []}`).
#        @return Dict[str, List[str]]: Numerically sorted dictionary of
#                `L#` -> cleaned lowercase phrase lists. Defaults to
#                `{"L1": []}` when `levels` is `None` or empty.
#        @raises ValueError: If a level key does not match `L<positive int>`
#                or a value is not a list.
# - ************************************************* */
def _normalize_keyword_levels(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    if not levels:
        return {"L1": []}

    parsed_by_num: Dict[int, List[str]] = {}
    for raw_key, raw_items in levels.items():
        key_clean = _sanitize_text(raw_key).upper()
        match = re.fullmatch(r"L([1-9]\d*)", key_clean)
        if not match:
            raise ValueError(
                f"Invalid keyword level key '{raw_key}'. Expected format like 'L1', 'L2', 'L3'."
            )
        if not isinstance(raw_items, list):
            raise ValueError(f"Keyword level '{key_clean}' must be a list of strings.")

        level_num = int(match.group(1))
        cleaned_items = [
            _sanitize_text(item).lower()
            for item in raw_items
            if _sanitize_text(item)
        ]
        parsed_by_num.setdefault(level_num, []).extend(cleaned_items)

    return {f"L{lvl}": parsed_by_num[lvl] for lvl in sorted(parsed_by_num.keys())}


# /* *************************************************
#        VALIDATE NON-NEGATIVE DURATION (INTERNAL HELPER)
#
#        @param raw_seconds (Any): Duration value in seconds or `None`.
#        @param field_name (str): Field label used in validation errors.
#        @return Optional[float]: Validated float seconds or `None`.
#        @raises ValueError: If value is a boolean, non-numeric, or `< 0`.
# - ************************************************* */
def _normalize_optional_seconds(raw_seconds: Any, field_name: str) -> Optional[float]:
    if raw_seconds is None:
        return None
    if isinstance(raw_seconds, bool) or not isinstance(raw_seconds, (int, float)):
        raise ValueError(f"{field_name} must be a number or None.")
    if raw_seconds < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return float(raw_seconds)


# /* *************************************************
#        STEP KEYWORD BUILDER FUNCTIONS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for each PEARLS step. Defaults to
#               `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary.
# - ************************************************* */
def setting_the_scene_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


def reactions_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


def description_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


def analysis_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


def summary_application_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


def pacing_time_allocation_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        PEARLS STEP SPECIFICATIONS TABLE
#
#        @var STEP_SPECS (List[Tuple[str, str, str, Callable]]): Ordered
#             step key, section title, evaluation description, and keyword
#             builder function for each of the 6 PEARLS debriefing steps.
# - ************************************************* */
STEP_SPECS: List[
    Tuple[str, str, str, Callable[[Optional[Dict[str, List[str]]]], Dict[str, List[str]]]]
] = [
    (
        "setting_the_scene_step",
        "Setting the Scene & Ground Rules",
        "Evaluate whether the instructor set ground rules, confidentiality, and psychological safety.",
        setting_the_scene_keywords,
    ),
    (
        "reactions_step",
        "Reactions Phase",
        "Evaluate whether the instructor invited initial emotional reactions and normalized stress.",
        reactions_keywords,
    ),
    (
        "description_step",
        "Description Phase",
        "Evaluate whether the instructor established a shared mental model of the scenario events.",
        description_keywords,
    ),
    (
        "analysis_step",
        "Analysis Phase",
        "Evaluate how the instructor blended learner self-assessment, advocacy-inquiry, and directive teaching.",
        analysis_keywords,
    ),
    (
        "summary_application_step",
        "Summary & Application Phase",
        "Evaluate how the instructor consolidated takeaways and connected them to clinical practice.",
        summary_application_keywords,
    ),
    (
        "pacing_time_allocation_step",
        "Pacing & Time Allocation",
        "Evaluate debriefing pacing, talk balance, and time management across phases.",
        pacing_time_allocation_keywords,
    ),
]
VALID_PEARLS_STEP_KEYS: set[str] = {spec[0] for spec in STEP_SPECS}


# /* *************************************************
#        CREATE PEARLS JSONS DIRECTORY (SECURITY HELPER)
#
#        @return Path: Resolved path pointing to the verified `PEARLS_jsons/`
#                folder inside the current working directory.
#        @raises ValueError: If `PEARLS_jsons` is a symlink escaping the
#                working directory or fails containment checks.
# - ************************************************* */
def create_pearls_jsons_directory() -> Path:
    cwd_resolved = Path.cwd().resolve()
    raw_dir = Path.cwd() / PEARLS_JSONS_DIR_NAME

    if raw_dir.is_symlink() and not raw_dir.resolve().is_relative_to(cwd_resolved):
        raise ValueError(
            "Security Violation: `PEARLS_jsons` symlink points outside working directory."
        )

    pearls_dir = (cwd_resolved / PEARLS_JSONS_DIR_NAME).resolve()
    if not pearls_dir.is_relative_to(cwd_resolved):
        raise ValueError("Security Violation: Invalid `PEARLS_jsons` directory path.")

    pearls_dir.mkdir(parents=True, exist_ok=True)
    return pearls_dir


# /* *************************************************
#        DETERMINE NEXT SCENARIO NUMBER & FILENAME
#
#        @param pearls_dir (Path): Verified `PEARLS_jsons/` directory path.
#        @return tuple[int, str]: `(next_number, "json_scenario<N>.json")`.
# - ************************************************* */
def get_next_scenario_filename(pearls_dir: Path) -> Tuple[int, str]:
    max_num = 0
    for entry in pearls_dir.iterdir():
        if entry.is_file():
            match = SCENARIO_FILENAME_PATTERN.fullmatch(entry.name)
            if match:
                max_num = max(max_num, int(match.group(1)))

    next_num = max_num + 1
    return next_num, f"{SCENARIO_FILE_PREFIX}{next_num}.json"


# /* *************************************************
#        VALIDATE & LOAD PYTHON TEMPLATE FILE (SECURITY HELPER)
#
#        @param raw_template_path (str | Path): Path to a user-edited `.py`
#               template file.
#        @return Dict[str, Any]: Extracted template settings containing
#                `title`, `required_allocated_seconds`,
#                `step_allocated_seconds`, and `step_levels_override`.
# - ************************************************* */
def load_python_template_config(raw_template_path: str | Path) -> Dict[str, Any]:
    cleaned_path = _sanitize_text(raw_template_path).strip('"').strip("'")
    if not cleaned_path:
        raise ValueError("Template file path cannot be empty.")

    template_path = Path(cleaned_path).expanduser().resolve()
    if not template_path.exists() or not template_path.is_file():
        raise FileNotFoundError(f"Template file not found: {template_path}")

    if template_path.suffix.lower() != ".py":
        raise ValueError(
            f"Unsupported template file type '{template_path.suffix}'. Expected a '.py' file."
        )

    file_size = template_path.stat().st_size
    if file_size <= 0 or file_size > MAX_TEMPLATE_BYTES:
        raise ValueError("Template file size is invalid or exceeds the 1 MB limit.")

    spec = importlib.util.spec_from_file_location("pearls_user_template", str(template_path))
    if spec is None or spec.loader is None:
        raise ValueError(f"Unable to load Python template module from '{template_path.name}'.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    clean_title = _sanitize_text(getattr(module, "TITLE", DEFAULT_DEBRIEF_TITLE)) or DEFAULT_DEBRIEF_TITLE
    allocated_seconds = _normalize_optional_seconds(
        getattr(module, "REQUIRED_ALLOCATED_SECONDS", None),
        "REQUIRED_ALLOCATED_SECONDS in template",
    )

    raw_step_times = getattr(module, "STEP_ALLOCATED_SECONDS", {}) or {}
    if not isinstance(raw_step_times, dict):
        raise ValueError("STEP_ALLOCATED_SECONDS in template must be a dictionary.")

    validated_step_times: Dict[str, Optional[float]] = {}
    for step_key, raw_sec in raw_step_times.items():
        clean_key = _sanitize_text(step_key)
        if clean_key not in VALID_PEARLS_STEP_KEYS:
            allowed_list = ", ".join(sorted(VALID_PEARLS_STEP_KEYS))
            raise ValueError(
                f"Unknown PEARLS step key '{clean_key}' in STEP_ALLOCATED_SECONDS. "
                f"Expected one of: {allowed_list}."
            )
        validated_step_times[clean_key] = _normalize_optional_seconds(
            raw_sec, f"STEP_ALLOCATED_SECONDS['{clean_key}']"
        )

    raw_overrides = getattr(module, "STEP_LEVELS_OVERRIDE", {}) or {}
    if not isinstance(raw_overrides, dict):
        raise ValueError("STEP_LEVELS_OVERRIDE in template must be a dictionary.")

    validated_overrides: Dict[str, Dict[str, List[str]]] = {}
    for step_key, step_levels in raw_overrides.items():
        clean_key = _sanitize_text(step_key)
        if clean_key not in VALID_PEARLS_STEP_KEYS:
            allowed_list = ", ".join(sorted(VALID_PEARLS_STEP_KEYS))
            raise ValueError(
                f"Unknown PEARLS step key '{clean_key}' in STEP_LEVELS_OVERRIDE. "
                f"Expected one of: {allowed_list}."
            )
        validated_overrides[clean_key] = _normalize_keyword_levels(step_levels)

    return {
        "title": clean_title,
        "required_allocated_seconds": allocated_seconds,
        "step_allocated_seconds": validated_step_times,
        "step_levels_override": validated_overrides,
    }


# /* *************************************************
#        ATOMIC WRITE JSON (INTERNAL HELPER)
#
#        @param output_filepath (Path): Destination `.json` path inside
#               `PEARLS_jsons/`.
#        @param payload (Dict[str, Any]): JSON-serializable PEARLS rubric
#               dictionary.
# - ************************************************* */
def _atomic_write_json(output_filepath: Path, payload: Dict[str, Any]) -> None:
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_filepath.parent,
            prefix=f".{output_filepath.stem}_",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            json.dump(payload, tmp_file, indent=4)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, output_filepath)
    except Exception:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


# /* *************************************************
#        BUILD PEARLS SKELETON PAYLOAD
#
#        @param doc_id (str): Identifier for the JSON rubric.
#        @param title (str): Rubric title.
#        @param required_allocated_seconds (Optional[float]): Target debrief
#               duration in seconds, or `None`.
#        @param step_allocated_seconds (Optional[Dict[str, Optional[float]]]):
#               Optional per-step mapping of `step_key -> seconds | None`.
#        @param step_levels_override (Optional[Dict[str, Dict[str, List[str]]]]):
#               Optional per-step mapping of `step_key -> {"L1": [...], ...}`.
#        @return Dict[str, Any]: PEARLS JSON structure ready for evaluation.
# - ************************************************* */
def build_pearls_skeleton_payload(
    doc_id: str = "json_scenario1",
    title: str = DEFAULT_DEBRIEF_TITLE,
    required_allocated_seconds: Optional[float] = None,
    step_allocated_seconds: Optional[Dict[str, Optional[float]]] = None,
    step_levels_override: Optional[Dict[str, Dict[str, List[str]]]] = None,
) -> Dict[str, Any]:
    overrides = step_levels_override if isinstance(step_levels_override, dict) else {}
    step_times = step_allocated_seconds if isinstance(step_allocated_seconds, dict) else {}
    sections = [
        {
            "pearls_step": key,
            "section_title": sec_title,
            "allocated_seconds": _normalize_optional_seconds(
                step_times.get(key), f"step_allocated_seconds['{key}']"
            ),
            "steps": [
                {
                    "step_id": idx,
                    "desc": desc,
                    "rationale": f"Evaluates instructor facilitation for {key}.",
                    "keywords": kw_fn(overrides.get(key)),
                }
            ],
        }
        for idx, (key, sec_title, desc, kw_fn) in enumerate(STEP_SPECS, start=1)
    ]
    return {
        "doc_id": re.sub(r"[^\w\-]", "_", _sanitize_text(doc_id)) or "json_scenario1",
        "title": _sanitize_text(title) or DEFAULT_DEBRIEF_TITLE,
        "summary": "Generic PEARLS simulation debriefing evaluation skeleton.",
        "citations": "PEARLS Healthcare Debriefing Framework",
        "version": "1.0",
        "required_allocated_seconds": _normalize_optional_seconds(
            required_allocated_seconds, "required_allocated_seconds"
        ),
        "sections": sections,
    }


# /* *************************************************
#        WRITE PEARLS SKELETON JSON FILE
#
#        @param title (str): Rubric title.
#        @param required_allocated_seconds (Optional[float]): Target debrief
#               duration in seconds, or `None`.
#        @param step_allocated_seconds (Optional[Dict[str, Optional[float]]]):
#               Optional per-step mapping of `step_key -> seconds | None`.
#        @param step_levels_override (Optional[Dict[str, Dict[str, List[str]]]]):
#               Optional per-step mapping of `step_key -> {"L1": [...], ...}`.
#        @return Optional[Path]: Path to written `json_scenario<N>.json` in
#                `PEARLS_jsons/`, or `None` on write error.
# - ************************************************* */
def write_pearls_skeleton_json(
    title: str = DEFAULT_DEBRIEF_TITLE,
    required_allocated_seconds: Optional[float] = None,
    step_allocated_seconds: Optional[Dict[str, Optional[float]]] = None,
    step_levels_override: Optional[Dict[str, Dict[str, List[str]]]] = None,
) -> Optional[Path]:
    pearls_dir = create_pearls_jsons_directory()
    _, filename = get_next_scenario_filename(pearls_dir)
    output_filepath = (pearls_dir / filename).resolve()

    if not output_filepath.is_relative_to(pearls_dir):
        raise ValueError("Security Violation: Invalid file destination path.")

    payload = build_pearls_skeleton_payload(
        doc_id=output_filepath.stem,
        title=title,
        required_allocated_seconds=required_allocated_seconds,
        step_allocated_seconds=step_allocated_seconds,
        step_levels_override=step_levels_override,
    )

    try:
        _atomic_write_json(output_filepath, payload)
        print(f"[PEARLS JSON BUILDER] Skeleton written to: {output_filepath}")
        return output_filepath
    except (OSError, TypeError) as err:
        print(f"[ERROR] Failed to write PEARLS skeleton JSON: {err}")
        return None


# /* *************************************************
#        BUILD FROM PYTHON TEMPLATE FILE
#
#        @param template_path (str | Path): Path to a user-edited `.py`
#               template file.
#        @return Optional[Path]: Path to written `json_scenario<N>.json`.
# - ************************************************* */
def build_from_python_template(template_path: str | Path) -> Optional[Path]:
    loaded = load_python_template_config(template_path)
    return write_pearls_skeleton_json(
        title=loaded["title"],
        required_allocated_seconds=loaded["required_allocated_seconds"],
        step_allocated_seconds=loaded["step_allocated_seconds"],
        step_levels_override=loaded["step_levels_override"],
    )


# /* *************************************************
#        MAIN ENTRY POINT
#
#        @return int (via sys.exit): 0 on success, 1 on error.
# - ************************************************* */
if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            build_from_python_template(sys.argv[1])
        else:
            write_pearls_skeleton_json()
    except (FileNotFoundError, ValueError, OSError) as err:
        print(f"\n[ERROR] Could not build PEARLS JSON skeleton: {err}")
        sys.exit(1)
