from celestia.shared.domain.types.tool_requirement import ToolRequirement

# git and claude need only be present: the spine Stack sets no minimum for git, and the
# pinned claude version is checked at start against the Factory-owned install.
REQUIRED_TOOLS: tuple[ToolRequirement, ...] = (
    ToolRequirement("uv", "0.11", "brew install uv"),
    ToolRequirement("tmux", "3.6b", "brew install tmux"),
    ToolRequirement("git", None, "brew install git"),
    ToolRequirement("gh", "2.103", "brew install gh"),
    ToolRequirement("claude", None, "brew install --cask claude-code"),
)
