# /* *************************************************
#        PEARLS SCENARIO TEMPLATE (`level_template.py`)
#
#        @note: Single editable Python template file passed directly
#        to `PEARLS_json_builder.py` via the command line:
#            python PEARLS_json_builder.py level_template.py
#
#        Edit `TITLE`, `REQUIRED_ALLOCATED_SECONDS`,
#        `STEP_ALLOCATED_SECONDS`, and `STEP_LEVELS_OVERRIDE` here.
#        Each step can have just `"L1"` or as many `"L1"`, `"L2"`,
#        `"L3"`, ... levels as needed.
# - ************************************************* */
from typing import Dict, List, Optional

TITLE = "SIM Scenario Pediatric Asthma Debrief Evaluator using PEARLS"

# Total target time for the full debrief session (in seconds), or None.
REQUIRED_ALLOCATED_SECONDS: Optional[float] = None

# Per-step target times (in seconds) for each PEARLS step, or None per step.
STEP_ALLOCATED_SECONDS: Dict[str, Optional[float]] = {
    "setting_the_scene_step": None,
    "reactions_step": None,
    "description_step": None,
    "analysis_step": None,
    "summary_application_step": None,
    "pacing_time_allocation_step": None,
}

STEP_LEVELS_OVERRIDE: Dict[str, Dict[str, List[str]]] = {
    "setting_the_scene_step": {
        "L1": ["ground rules", "confidentiality"],
        "L2": ["psychological safety", "learning environment"],
    },
    "reactions_step": {
        "L1": ["how are you feeling", "initial reactions"],
        "L2": ["normalize emotions", "decompress"],
    },
    "description_step": {
        "L1": ["summarize the case", "what happened"],
        "L2": ["shared mental model", "clinical events"],
    },
    "analysis_step": {
        "L1": ["plus delta", "what went well"],
        "L2": ["advocacy inquiry", "i noticed"],
        "L3": ["clinical rationale", "patient safety"],
    },
    "summary_application_step": {
        "L1": ["key takeaway", "main lesson"],
        "L2": ["clinical practice", "future care"],
    },
    "pacing_time_allocation_step": {
        "L1": ["time check", "pacing"],
        "L2": ["student talk time", "facilitation balance"],
    },
}
