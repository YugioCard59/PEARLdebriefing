# /* *************************************************
#        PEARLS LEVEL DICTIONARY TEMPLATE (`level_dict_template.py`)
#
#        @note: Editable Python template file that you can pass directly
#        to `PEARLS_json_builder.py` via the command line:
#            python PEARLS_json_builder.py level_dict_template.py
#
#        Edit `TITLE`, `REQUIRED_ALLOCATED_SECONDS`, and
#        `STEP_LEVELS_OVERRIDE` below for any of the 6 PEARLS steps.
#        Each step can have just `"L1"` or as many `"L1"`, `"L2"`,
#        `"L3"`, ... levels as needed.
# - ************************************************* */
from typing import Dict, List, Optional

TITLE = "SIM Scenario Pediatric Asthma Debrief Evaluator using PEARLS"

# Optional: set a float/int in seconds later (e.g., 1200.0 for 20 min) or keep None.
REQUIRED_ALLOCATED_SECONDS: Optional[float] = None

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
