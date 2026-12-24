# /* *************************************************
#        MODULE OVERVIEW & IMPORTS
#
#        @note: PEARLS Debriefing JSON Skeleton Builder
#        (`PEARLS_json_builder.py`).
#        Generates a clean, generic PEARLS JSON evaluation skeleton without
#        requiring an input `.txt` file, writing numbered output files
#        (`json_scenario1.json`, `json_scenario2.json`, ...) into the
#        `PEARLS_jsons/` directory based on existing files there.
#
#        Provides dedicated keyword-builder functions for each PEARLS step:
#        - `setting_the_scene_keywords`
#        - `reactions_keywords`
#        - `description_keywords`
#        - `analysis_keywords`
#        - `summary_application_keywords`
#        - `pacing_time_allocation_keywords`
#
#        Security & Clean Coding Safeguards:
#        - Validates `PEARLS_jsons/` directory containment and rejects
#          symlinks escaping the working directory (`Path.resolve()` +
#          `is_relative_to()`).
#        - Enforces strict `json_scenario<N>.json` naming (`N >= 1`) and
#          performs atomic writes via temp file + `os.fsync()` +
#          `os.replace()`.
#        - Sanitizes string inputs to remove ASCII control characters.
# - ************************************************* */
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Dict, List, Optional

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
#        @var DEFAULT_DEBRIEF_TITLE (str): Default title for the generic
#             PEARLS evaluation JSON skeleton.
# - ************************************************* */
PEARLS_JSONS_DIR_NAME = "PEARLS_jsons"
SCENARIO_FILE_PREFIX = "json_scenario"
SCENARIO_FILENAME_PATTERN = re.compile(r"^json_scenario([1-9]\d*)\.json$", re.IGNORECASE)
DEFAULT_DEBRIEF_TITLE = (
    "SIM Scenario [Insert Scenario Description] Debrief Evaluator using PEARLS"
)


# /* *************************************************
#        SANITIZE STRING VALUE (SECURITY HELPER)
#
#        @param raw_value (Any): Untrusted string or value to clean.
#        @return str: String stripped of ASCII control characters and
#                surrounding whitespace.
#        @note: Prevents control-character/log injection when building
#        titles, IDs, or keyword lists.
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
#                (such as `L1`, `L2`, `L3`) or a value is not a list.
#        @note: Lets each step use a single `L1` list or however many `L#`
#        lists are needed for evaluation.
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

    return {
        f"L{lvl}": parsed_by_num[lvl] for lvl in sorted(parsed_by_num.keys())
    }


# /* *************************************************
#        SETTING THE SCENE KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for setting the scene / prebriefing
#               ground rules. Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `setting_the_scene_step`.
#        @note: Placeholder builder for the `setting_the_scene_step` section
#        of the PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def setting_the_scene_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        REACTIONS KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for the PEARLS Reactions phase
#               (emotional decompression). Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `reactions_step`.
#        @note: Placeholder builder for the `reactions_step` section of the
#        PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def reactions_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        DESCRIPTION KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for the PEARLS Description phase
#               (shared mental model of case events). Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `description_step`.
#        @note: Placeholder builder for the `description_step` section of the
#        PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def description_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        ANALYSIS KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for the PEARLS Analysis phase
#               (self-assessment, advocacy-inquiry, directive teaching).
#               Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `analysis_step`.
#        @note: Placeholder builder for the `analysis_step` section of the
#        PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def analysis_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        SUMMARY & APPLICATION KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for the PEARLS Summary &
#               Application phase. Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `summary_application_step`.
#        @note: Placeholder builder for the `summary_application_step` section
#        of the PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def summary_application_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        PACING & TIME ALLOCATION KEYWORDS
#
#        @param levels (Optional[Dict[str, List[str]]]): Optional `L1`, `L2`,
#               ... keyword/phrase lists for debrief pacing, time allocation,
#               and overall facilitation. Defaults to `{"L1": []}`.
#        @return Dict[str, List[str]]: Normalized `L#` keyword dictionary
#                for `pacing_time_allocation_step`.
#        @note: Placeholder builder for the `pacing_time_allocation_step`
#        section of the PEARLS JSON skeleton. Add phrases later as needed.
# - ************************************************* */
def pacing_time_allocation_keywords(
    levels: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, List[str]]:
    return _normalize_keyword_levels(levels)


# /* *************************************************
#        CREATE PEARLS JSONS DIRECTORY (SECURITY HELPER)
#
#        @return Path: Resolved path pointing to the verified `PEARLS_jsons/`
#                folder inside the current working directory.
#        @raises ValueError: If `PEARLS_jsons` is a symlink escaping the
#                working directory or fails containment checks.
#        @raises OSError: If creating `PEARLS_jsons/` fails.
#        @note: Finds or creates `./PEARLS_jsons` safely inside `Path.cwd()`
#        with symlink-escape and path-containment checks.
# - ************************************************* */
def create_pearls_jsons_directory() -> Path:
    cwd_resolved = Path.cwd().resolve()
    raw_dir = Path.cwd() / PEARLS_JSONS_DIR_NAME

    if raw_dir.is_symlink():
        resolved_link = raw_dir.resolve()
        if not resolved_link.is_relative_to(cwd_resolved):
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
#        @return tuple[int, str]: `(next_number, filename)` where `filename`
#                is `"json_scenario<next_number>.json"` (e.g.,
#                `"json_scenario1.json"` when empty, or
#                `"json_scenario2.json"` when `json_scenario1.json` exists).
#        @note: Scans `PEARLS_jsons/` for existing files matching
#        `json_scenario<N>.json`, finds the highest existing `N` (or `0` if
#        none exist), and returns `N + 1`.
# - ************************************************* */
def get_next_scenario_filename(pearls_dir: Path) -> tuple[int, str]:
    max_num = 0
    for entry in pearls_dir.iterdir():
        if not entry.is_file():
            continue
        match = SCENARIO_FILENAME_PATTERN.fullmatch(entry.name)
        if match:
            existing_num = int(match.group(1))
            if existing_num > max_num:
                max_num = existing_num

    next_num = max_num + 1
    filename = f"{SCENARIO_FILE_PREFIX}{next_num}.json"
    return next_num, filename


# /* *************************************************
#        ATOMIC WRITE JSON (INTERNAL HELPER)
#
#        @param output_filepath (Path): Destination `.json` path inside
#               `PEARLS_jsons/`.
#        @param payload (Dict[str, Any]): JSON-serializable PEARLS rubric
#               dictionary.
#        @return None
#        @raises OSError | TypeError: If writing or serializing JSON fails.
#        @note: Writes to a temporary file inside `PEARLS_jsons/`, calls
#        `os.fsync()`, and atomically replaces the target file via
#        `os.replace()`.
# - ************************************************* */
def _atomic_write_json(output_filepath: Path, payload: Dict[str, Any]) -> None:
    parent_dir = output_filepath.parent
    tmp_path: Optional[Path] = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent_dir,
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
#        @param doc_id (str): Identifier for the JSON rubric (e.g.,
#               `"json_scenario1"`).
#        @param title (str): Rubric title. Defaults to
#               `DEFAULT_DEBRIEF_TITLE`.
#        @param required_allocated_seconds (Optional[float]): Optional target
#               debrief duration in seconds (`None` until configured later).
#        @param step_levels_override (Optional[Dict[str, Dict[str, List[str]]]]):
#               Optional per-step mapping of `step_key -> {"L1": [...], ...}`.
#        @return Dict[str, Any]: Generic PEARLS JSON structure ready to feed
#                into the PEARLS evaluation program.
#        @note: Assembles sections clearly labelled by each PEARLS step key
#        (`pearls_step`) and title (`section_title`), with adaptable `L#`
#        keyword dictionaries per step.
# - ************************************************* */
def build_pearls_skeleton_payload(
    doc_id: str = "json_scenario1",
    title: str = DEFAULT_DEBRIEF_TITLE,
    required_allocated_seconds: Optional[float] = None,
    step_levels_override: Optional[Dict[str, Dict[str, List[str]]]] = None,
) -> Dict[str, Any]:
    clean_doc_id = re.sub(r"[^\w\-]", "_", _sanitize_text(doc_id)) or "json_scenario1"
    clean_title = _sanitize_text(title) or DEFAULT_DEBRIEF_TITLE
    overrides = step_levels_override if isinstance(step_levels_override, dict) else {}

    step_definitions = [
        (
            "setting_the_scene_step",
            "Setting the Scene & Ground Rules",
            "Evaluate whether the instructor set ground rules, confidentiality, and psychological safety.",
            setting_the_scene_keywords(overrides.get("setting_the_scene_step")),
        ),
        (
            "reactions_step",
            "Reactions Phase",
            "Evaluate whether the instructor invited initial emotional reactions and normalized stress.",
            reactions_keywords(overrides.get("reactions_step")),
        ),
        (
            "description_step",
            "Description Phase",
            "Evaluate whether the instructor established a shared mental model of the scenario events.",
            description_keywords(overrides.get("description_step")),
        ),
        (
            "analysis_step",
            "Analysis Phase",
            "Evaluate how the instructor blended learner self-assessment, advocacy-inquiry, and directive teaching.",
            analysis_keywords(overrides.get("analysis_step")),
        ),
        (
            "summary_application_step",
            "Summary & Application Phase",
            "Evaluate how the instructor consolidated takeaways and connected them to clinical practice.",
            summary_application_keywords(overrides.get("summary_application_step")),
        ),
        (
            "pacing_time_allocation_step",
            "Pacing & Time Allocation",
            "Evaluate debriefing pacing, talk balance, and time management across phases.",
            pacing_time_allocation_keywords(overrides.get("pacing_time_allocation_step")),
        ),
    ]

    sections: List[Dict[str, Any]] = []
    for step_num, (step_key, section_title, step_desc, kw_dict) in enumerate(
        step_definitions, start=1
    ):
        sections.append({
            "pearls_step": step_key,
            "section_title": section_title,
            "steps": [
                {
                    "step_id": step_num,
                    "desc": step_desc,
                    "rationale": f"Evaluates instructor facilitation for {step_key}.",
                    "keywords": kw_dict,
                }
            ],
        })

    return {
        "doc_id": clean_doc_id,
        "title": clean_title,
        "summary": "Generic PEARLS simulation debriefing evaluation skeleton.",
        "citations": "PEARLS Healthcare Debriefing Framework",
        "version": "1.0",
        "required_allocated_seconds": required_allocated_seconds,
        "sections": sections,
    }


# /* *************************************************
#        WRITE PEARLS SKELETON JSON FILE
#
#        @param title (str): Rubric title. Defaults to
#               `DEFAULT_DEBRIEF_TITLE`.
#        @param required_allocated_seconds (Optional[float]): Optional target
#               debrief time in seconds (`None` until configured later).
#        @return Optional[Path]: Resolved path to the written
#                `json_scenario<N>.json` file inside `PEARLS_jsons/`, or
#                `None` if writing fails.
#        @raises ValueError: If directory containment or destination path
#                validation fails.
#        @note: Checks `PEARLS_jsons/` for existing `json_scenario<N>.json`
#        files, picks the next number (`json_scenario1.json` if empty,
#        `json_scenario2.json` if `json_scenario1.json` exists, etc.), and
#        writes the skeleton atomically into `PEARLS_jsons/`.
# - ************************************************* */
def write_pearls_skeleton_json(
    title: str = DEFAULT_DEBRIEF_TITLE,
    required_allocated_seconds: Optional[float] = None,
) -> Optional[Path]:
    pearls_dir = create_pearls_jsons_directory()
    _, filename = get_next_scenario_filename(pearls_dir)
    output_filepath = (pearls_dir / filename).resolve()

    if not output_filepath.is_relative_to(pearls_dir):
        raise ValueError("Security Violation: Invalid file destination path.")

    doc_stem = output_filepath.stem
    payload = build_pearls_skeleton_payload(
        doc_id=doc_stem,
        title=title,
        required_allocated_seconds=required_allocated_seconds,
    )

    try:
        _atomic_write_json(output_filepath, payload)
        print(f"[PEARLS JSON BUILDER] Skeleton written to: {output_filepath}")
        return output_filepath
    except (OSError, TypeError) as err:
        print(f"[ERROR] Failed to write PEARLS skeleton JSON: {err}")
        return None


# /* *************************************************
#        MAIN ENTRY POINT
#
#        @return int (via sys.exit): 0 on success, 1 on error.
#        @note: Generates the next numbered `json_scenario#.json` skeleton
#        inside `PEARLS_jsons/` without needing an input text file.
# - ************************************************* */
if __name__ == "__main__":
    try:
        write_pearls_skeleton_json()
    except (ValueError, OSError) as err:
        print(f"\n[ERROR] Could not build PEARLS JSON skeleton: {err}")
        sys.exit(1)