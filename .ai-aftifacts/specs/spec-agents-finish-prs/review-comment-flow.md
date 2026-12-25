# Life of one review comment

```mermaid
flowchart LR
    A[Review Agent<br/>writes a comment] --> B{Owner Agent<br/>reads it}
    B -->|agrees| C[Fixes, pushes,<br/>replies: done + commit]
    B -->|not clear or disagrees| D[Replies: question<br/>or reason]
    C --> E{Review Agent<br/>checks}
    D --> E
    E -->|finished| F[Replies and<br/>resolves the thread]
    E -->|not finished| G[Replies: what is missing]
    G --> B
    G -->|10 exchanges| H[One question<br/>to the User]
    F --> I[All resolved:<br/>PR can merge]
```

| Step | Who | What is on GitHub after it |
| --- | --- | --- |
| Comment | review Agent | One thread per point, on the code line when possible |
| Answer | owner Agent | One reply in the thread: `done` with the commit, a question, or a reason |
| Settle | review Agent | One reply; the thread is resolved when the point is finished |

- A comment at PR level has no thread that GitHub can resolve. The owner Agent answers it in one comment, and the review Agent hides it as resolved when it is finished.
- A finding that the review Agent withdraws is resolved with the reason.
