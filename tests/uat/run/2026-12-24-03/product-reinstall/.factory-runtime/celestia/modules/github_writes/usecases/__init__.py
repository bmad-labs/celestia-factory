from celestia.modules.github_writes.usecases.open_issue_usecase import OpenIssueUseCase
from celestia.modules.github_writes.usecases.open_pr_usecase import OpenPrUseCase
from celestia.modules.github_writes.usecases.post_comment_usecase import PostCommentUseCase
from celestia.modules.github_writes.usecases.push_own_branch_usecase import PushOwnBranchUseCase

USE_CASES = [
    PushOwnBranchUseCase,
    OpenPrUseCase,
    PostCommentUseCase,
    OpenIssueUseCase,
]
