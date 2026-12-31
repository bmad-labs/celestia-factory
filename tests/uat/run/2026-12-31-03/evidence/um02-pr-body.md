**[Ganyu · Dev Agent]**

The runner now reads the build from the worktree and never from the model's words.

**Your turn:** only when the Factory asks you in a comment here.

```mermaid
flowchart TB
    accTitle: Before and after this change
    accDescr: Before this change. Step 1 is The build ends. Step 2 is The runner reads the report. After this change. Step 1 is The build ends. Step 2 is NEW the runner reads the files.
    subgraph before["Before"]
        direction LR
        before1["The build ends"]
        before2["The runner reads the report"]
        before1 --> before2
    end
    subgraph after["After this change"]
        direction LR
        after1["The build ends"]
        after2["NEW#58; the runner reads the files"]
        after1 --> after2
    end
    before --> after
    style before fill:#ffe3e0,stroke:#b42318,color:#000000
    style after fill:#dcf5e3,stroke:#1a7f37,color:#000000
```

| What changes | Why |
| --- | --- |
| The runner reads the files | A report can be wrong |

## Built
One result read behind hook.stop and the loop.

## Decided
A blocked result is the send-back.

Closes #40

<!-- factory-agent=lab-1-dev; key=pr:4-5:46aa5f65f159 -->