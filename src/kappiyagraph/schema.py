"""Ontology constants shared across the pipeline (mirrors ontology/kappiyagraph.ttl)."""

EPICS = ("silappatikaram", "manimekalai")
EPIC_CODE = {"silappatikaram": "SIL", "manimekalai": "MAN"}

VALENCES = ("CARE", "HARM", "JUSTICE", "REFORM")

VALENCE_CLASSES = {
    "CARE": ["FEED", "GIVE_ALMS", "PROTECT", "CONSOLE", "HEAL", "GIVE", "RESCUE_RELEASE"],
    "HARM": ["KILL", "WOUND_STRIKE", "DECEIVE", "FALSE_ACCUSE", "DESTROY_BURN", "IMPRISON",
             "ABANDON", "CURSE", "WAR_CONQUER", "ABDUCT"],
    "JUSTICE": ["JUDGE", "PUNISH", "CHALLENGE_VERDICT", "PROVE_TESTIFY", "ACKNOWLEDGE_WRONG",
                "RETRIBUTION", "FORGIVE"],
    "REFORM": ["TRANSFORM_INSTITUTION", "ESTABLISH", "REQUEST_REFORM", "CONVERT"],
}
CLASS_VALENCE = {c: v for v, classes in VALENCE_CLASSES.items() for c in classes}

LAYER_CLASSES = {
    "SOCIAL": ["MARRY", "SEPARATE", "REUNITE", "PURSUE_ROMANTICALLY", "ACCOMPANY", "PERFORM_ART",
               "REQUEST", "LAMENT", "ABANDON"],
    "POLITICAL": ["JUDGE", "PUNISH", "CHALLENGE_VERDICT", "PROVE_TESTIFY", "ACKNOWLEDGE_WRONG",
                  "FALSE_ACCUSE", "IMPRISON", "WAR_CONQUER", "COMMAND", "TRANSFORM_INSTITUTION",
                  "ESTABLISH", "REQUEST_REFORM"],
    "MORAL": ["FEED", "GIVE_ALMS", "PROTECT", "CONSOLE", "HEAL", "GIVE", "RESCUE_RELEASE", "KILL",
              "WOUND_STRIKE", "DECEIVE", "DESTROY_BURN", "CURSE", "ABDUCT", "RETRIBUTION",
              "FORGIVE", "VOW"],
    "PHILOSOPHICAL": ["TEACH", "DEBATE_QUESTION", "WORSHIP", "RENOUNCE", "CONVERT",
                      "REBIRTH_RECOGNITION"],
    "NARRATIVE": ["SPEAK", "TRAVEL", "PERCEIVE_LEARN", "BELIEF", "DIVINE_INTERVENTION", "DIE", "OTHER"],
}
CLASS_LAYER = {c: layer for layer, classes in LAYER_CLASSES.items() for c in classes}

STATUSES = ("NARRATED_EVENT", "REPORTED_EVENT", "SPEECH_ACT", "BELIEF", "HYPOTHETICAL",
            "PROPHECY", "DOCTRINAL", "EMBEDDED_PAST", "METAPHORICAL")

# Action vs discourse (R_action / R_discourse). SPEECH_ACT counts as enacted: a request or a
# consolation performed in speech is still an act. graphs.py reports the stricter split too.
ENACTED = frozenset({"NARRATED_EVENT", "REPORTED_EVENT", "EMBEDDED_PAST", "SPEECH_ACT"})
DISCUSSED = frozenset({"DOCTRINAL", "HYPOTHETICAL", "PROPHECY", "BELIEF", "METAPHORICAL"})

ROLES = ("initiator", "target", "beneficiary", "addressee")


def is_enacted(event: dict, strict: bool = False) -> bool:
    if event.get("polarity") == "negated":
        return False
    if strict and event["narrative_status"] == "SPEECH_ACT":
        return False
    return event["narrative_status"] in ENACTED
