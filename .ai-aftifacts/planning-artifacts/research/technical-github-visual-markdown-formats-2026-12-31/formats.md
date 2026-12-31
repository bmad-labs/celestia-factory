# Ready formats for text on GitHub

Copy a format, then change the words. The shop in the examples is invented. The reasons and the sources are in [research.md](research.md).

## The shape of every message

```text
┌──────────────────────────────────────────────┐
│ 1. ANSWER      one line: the result          │  read in 5 seconds
│ 2. YOUR TURN   what the reader must do       │
├──────────────────────────────────────────────┤
│ 3. PICTURE     one, with one sentence above  │  read in 30 seconds
│ 4. TABLE       change and reason, 5 rows max │
├──────────────────────────────────────────────┤
│ 5. ▸ Technical details   (closed)            │  only when needed
└──────────────────────────────────────────────┘
```

## Which picture for which message

| The reader must understand | Use | Do not use |
| --- | --- | --- |
| What is different now | Before and after flowchart | Two long paragraphs |
| Where the work is | One row of steps, with the current step marked | A list of dates |
| Who talks to whom, and where it breaks | Sequence diagram | A flowchart with many crossing arrows |
| Which path a rule takes (if, else) | Flowchart with a question box | A numbered list |
| Which states a thing can have | State diagram | A paragraph |
| What the screen looks like | Screenshots, side by side in a table | A diagram |
| Exact values, names, choices | Table | A chart |
| Changed code or changed numbers | `diff` block | A screenshot of text |
| One simple fact | **One sentence, no picture** | A diagram with 2 boxes |

## Rules for a Mermaid picture

| Rule | Why |
| --- | --- |
| Say the point of the picture in one sentence directly above it | The GitHub app can show only the source text |
| Use 3 to 8 boxes. For more, make two pictures or a table | Fewer elements are easier to understand. The number 8 is our choice, not a measured limit |
| Keep it narrow: at most 5 boxes with short labels side by side. For more, put them below each other | A wide picture shrinks, and its text gets tiny. We saw this in our own test |
| Mark the important box with a word **and** a colour: `NEW`, `BREAKS HERE`, `(we are here)` | Some readers do not see the colour |
| Put `color:#000000` in each `classDef` that sets a `fill` | Without it, the text can disappear in dark mode |
| Put each label in double quotes. Start it with a verb when it is a step | Special characters break the drawing |
| Add `accTitle` and `accDescr` | They give a screen reader a title and a description. We did not test this on GitHub |
| Keep the picture out of a closed `<details>` block | We found no proof that GitHub draws it correctly there |

## Format 1: PR description

Use it for each pull request. The title says what the user gets, not which file changed.

````markdown
**A locked account now opens again by itself after 15 minutes.** Before, only support could open it.

**Your turn:** nothing. The Factory merges this when the checks pass.

The last step is new:

```mermaid
flowchart TB
    accTitle: Before and after this change
    accDescr: Before, support opened a locked account. Now it opens after 15 minutes.
    subgraph before["Before"]
        direction LR
        b1["Enter 5 wrong passwords"] --> b2["Account locks"] --> b3["Support opens it"]
    end
    subgraph after["After this change"]
        direction LR
        a1["Enter 5 wrong passwords"] --> a2["Account locks"] --> a3["NEW: opens after 15 minutes"]
    end
    before --> after
    classDef changed fill:#ffe08a,stroke:#8a6100,stroke-width:3px,color:#000000
    class a3 changed
```

| What changes | Why |
| --- | --- |
| The lock ends after 15 minutes | Customers do not wait for support |
| The page shows the time that is left | Customers know when to try again |

**Decided without you:** the 15 minutes. The plan did not give a number.

<details>
<summary>Technical details</summary>

- Story: `2.3`
- Tests: 14 new, all pass

</details>
````

## Format 2: Review result

Use one comment for each pull request. Edit it after each round, and do not add a new one.

````markdown
## Not ready: 1 problem to fix

**Next:** the developer fixes problem 1. You do nothing.

| # | Problem | How bad | State |
| --- | --- | --- | --- |
| 1 | A customer can stay locked for ever | 🔴 High: blocks the merge | Open |
| 2 | The message has a typing error | 🟡 Low | ✅ Fixed |

**Problem 1.** The lock time is not saved when the server restarts. This change repairs it:

```diff
- lock_until = memory.get(user)
+ lock_until = database.get(user)
```

**Not checked:** the page on a phone.

<details>
<summary>Round 1: what was fixed</summary>

- Problem 2: the typing error

</details>
````

When the comment points at one line of code, put it on that line and use GitHub's `suggestion` block.

## Format 3: Question that needs an answer

The question comes first, and the background comes last.

````markdown
## When does a locked account open again?

> [!IMPORTANT]
> Answer with a number before **Friday 2 January, 18:00**. After that, the Factory uses reply 1.

| Reply | Your choice | What happens |
| --- | --- | --- |
| **1** (recommended) | After 15 minutes | The customer waits. You have no extra work |
| **2** | Only when you open it | Each locked customer writes to you |

**Why reply 1:** it gives you no extra work, and you can change it later.

The work waits at the third step:

```mermaid
flowchart LR
    accTitle: Where the work waits
    accDescr: The plan and the page are ready. The lock rule waits for your answer.
    s1["Plan"] --> s2["Build the page"] --> s3["Build the lock<br/>(we are here)"] --> s4["Review"]
    classDef current fill:#ffe08a,stroke:#8a6100,stroke-width:3px,color:#000000
    class s3 current
```

**Background:** after 5 wrong passwords, the page locks the account. The plan does not say how it opens again.

<details>
<summary>Technical details</summary>

- Story: `2.3`

</details>
````

## Format 4: Status update

Use one comment or one issue. Edit it when the state changes.

````markdown
## On track: 3 of 5 parts are done

**Your turn:** nothing.

The sign-in page is in review:

```mermaid
flowchart LR
    accTitle: Progress of the sign-in work
    accDescr: Plan and build are done. Review runs now. Merge comes next.
    s1["Plan<br/>(done)"] --> s2["Build<br/>(done)"] --> s3["Review<br/>(we are here)"] --> s4["Merge<br/>(next)"]
    classDef current fill:#ffe08a,stroke:#8a6100,stroke-width:3px,color:#000000
    class s3 current
```

| Part | State |
| --- | --- |
| Sign up | ✅ Done |
| Sign out | ✅ Done |
| Change the name | ✅ Done |
| Sign in | 🔵 In review |
| Reset the password | ⚪ Not started |

**Changed since yesterday:** sign out is done.
````

Use `On track`, `At risk` or `Blocked` as the first words. When the work is blocked, **Your turn** says what is needed.

## Format 5: Bug issue

````markdown
**The export fails for shops with more than 10,000 orders.** They get no file. Small shops have no problem.

| You expect | You get | How often |
| --- | --- | --- |
| A file after some seconds | An error after 30 seconds | Each time |

The database is too slow, so the page stops waiting:

```mermaid
sequenceDiagram
    accTitle: Where the export fails
    accDescr: The database needs 45 seconds, but the page stops after 30 seconds.
    actor User
    participant Page
    participant Server
    participant Database
    User->>Page: Press Export
    Page->>Server: Ask for the file
    Server->>Database: Read all orders
    Note over Server,Database: BREAKS HERE - takes 45 seconds
    Page--xUser: Shows an error after 30 seconds
```

**See it yourself**

1. Open a shop with more than 10,000 orders.
2. Press **Export**.
3. Wait 30 seconds.

<details>
<summary>Error text and versions</summary>

```text
TimeoutError: no answer after 30 s
```

</details>
````

Paste the error as text. A person can search text, but not a picture of text.

## Format 6: Blueprint change

````markdown
## ✅ This change fits your direction

**Your turn:** nothing. To take it back, write `undo` in the issue of the day.

**In one sentence:** the design now says when a locked account opens again.

The arrow marked NEW is the change:

```mermaid
stateDiagram-v2
    accTitle: States of an account after this change
    accDescr: A locked account now opens again after 15 minutes.
    [*] --> Open
    Open --> Locked: 5 wrong passwords
    Locked --> Open: NEW - after 15 minutes
    Locked --> Closed: the user asks for it
    Closed --> [*]
```

| | Before | Now |
| --- | --- | --- |
| Locked account | The design said nothing | Opens after 15 minutes |

**Why:** the developer needs this rule to finish the sign-in page.
````

When the change conflicts, start with `## ⚠️ This change conflicts with your direction`, then name the sentence that it conflicts with.

## Check before you post

- [ ] The first line gives the answer. A person who reads only that line knows the result.
- [ ] The text says what the reader must do, or "nothing".
- [ ] The text is still clear when you delete the picture.
- [ ] There is at most one alert box, and it is not in a list or in a `<details>` block.
- [ ] There is an empty line after `</summary>` and before `</details>`.
- [ ] The full text is shorter than 65,536 characters.
- [ ] An existing comment is edited. A new one is posted only when a person must act.
