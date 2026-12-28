"""The three labels every Factory start makes, so an issue can carry one from its first day (github.md)."""

STORY_LABEL = "factory:story"
FACTORY_LABELS = (STORY_LABEL, "factory:escalation", "factory:release")
# On a PR that only the User can merge; no grade label replaces it.
MANUAL_LABEL = "Manual"
# What a PR is for, by the kind its head branch starts with. Each Factory PR carries exactly one.
CATEGORY_LABELS = {
    "proposal": "Factory Enhancement",
    "plan": "Plan",
    "wiki": "Memory Update",
    "story": "Implement",
    "setup": "Implement",
    "blueprint": "Design",
    "retro": "Retrospective",
}
