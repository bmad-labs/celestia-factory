from celestia.shared.domain.types.tool_requirement import ToolRequirement

# git needs only be present: the spine Stack sets no minimum for it. Claude Code is not here: the
# Factory installs the pinned version itself, apart from the User's, and `install-check` judges that
# install (AD-22).
REQUIRED_TOOLS: tuple[ToolRequirement, ...] = (
    ToolRequirement("uv", "0.11", "brew install uv"),
    ToolRequirement("tmux", "3.6b", "brew install tmux"),
    ToolRequirement("git", None, "brew install git"),
    ToolRequirement("gh", "2.103", "brew install gh"),
)
