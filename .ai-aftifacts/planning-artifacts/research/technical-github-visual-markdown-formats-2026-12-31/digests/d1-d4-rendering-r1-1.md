# Digest d1-d4, rendering, round 1, part 1

Topic: what GitHub renders in PR descriptions, issues and comments, and how a GitHub App can show an image there.

Evidence level, stated per claim:

- **page**: page fetched. The fetch tool returns an extract made by a small model, so check a quote on the page before you publish it.
- **snippet**: seen only in a search result summary. Page not opened. Quote text is the search summary's wording.

No claim was tested on a live GitHub repository.

## A. What GitHub renders

### A1. Mermaid renders in issues and pull requests

- claim: Mermaid, GeoJSON, TopoJSON and ASCII STL code blocks render in Issues, Discussions, pull requests, wikis and Markdown files.
- source: https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: behaviour
- evidence: page
- quote: "Diagram rendering is available in GitHub Issues, GitHub Discussions, pull requests, wikis, and Markdown files."

### A2. How to find the Mermaid version

- claim: A `mermaid` code block that contains only `info` shows the Mermaid version GitHub runs. The page, as extracted, gives no version number and no size limit.
- source: https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: version/compatibility
- evidence: page
- quote: none verbatim; the extract paraphrased this passage

### A3. Mermaid upstream limits

- claim: Mermaid's default caps are 50000 for source length, 5000 rendered edges, 10000 nodes and container nesting depth 100. A site sets them at initialization. Whether GitHub keeps these defaults is not known.
- source: https://mermaid.js.org/config/schema-docs/config.html
- publisher: Mermaid
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: medium for Mermaid, low for GitHub
- class: limit
- evidence: snippet
- quote: "default caps of 50000 for source length and 5000 for rendered edges per diagram"

### A4. Mermaid links can fail on a normal click

- claim: A 2024 community thread says a normal click on a Mermaid `click` link did nothing on GitHub, while Ctrl/Cmd-click opened it. Current state not checked.
- source: https://github.com/orgs/community/discussions/106690
- publisher: GitHub Community (user report)
- pub_date: 2024 (year from search summary)
- accessed: 2026-12-31
- confidence: low
- class: behaviour
- evidence: snippet
- quote: "Clicking did nothing, though command or control clicking opened the URL in a new tab"

### A5. Causes of "Unable to render rich display"

- claim: Pull requests that repaired Mermaid blocks on GitHub name these causes: a semicolon inside a statement, unquoted labels with quotes or apostrophes, HTML entities decoded before Mermaid reads them, the reserved word `Link` in `sequenceDiagram`, and a gantt task with no start or duration.
- source: https://github.com/OpenVTC/verifiable-trust-infrastructure/pull/1455 (semicolons). The search summary did not tie each other cause to a URL; the result set also held https://github.com/ellmos-ai/cowork-protocol/pull/3, https://github.com/pun33t19/kavach/pull/22 and https://github.com/tech-leads-club/harness-toolkit/pull/18, not opened.
- publisher: individual repositories on GitHub
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium that these causes occur, low on how common each is
- class: pattern
- evidence: snippet
- quote: "One PR fixed seven mermaid blocks across three docs pages this way"

### A6. A local Mermaid parse does not prove that GitHub renders the block

- claim: Several authors report blocks that passed a local parser and still failed on GitHub.
- source: same result set as A5; URL per author not captured
- publisher: individual repositories on GitHub
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium
- class: pattern
- evidence: snippet
- quote: "a local parser or the Mermaid live editor will not catch this class of mistake"

### A7. Mermaid can be blocked by a managed browser

- claim: Diagrams are drawn in a sandboxed iframe from another host, `viewscreen.githubusercontent.com`. A browser policy that blocks that host stops all diagrams.
- source: https://github.com/orgs/community/discussions/203196
- publisher: GitHub Community (user report)
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium
- class: behaviour
- evidence: snippet
- quote: "a blocked viewscreen.githubusercontent.com domain was the cause in one org's managed browser setup"

### A8. GitHub Mobile shows Mermaid as source text

- claim: User reports say the GitHub mobile app shows raw Mermaid source. A 2022 reply said support was not on the roadmap. No page found that says this was fixed; no official current statement found either.
- source: https://github.com/orgs/community/discussions/11595 ; https://github.com/orgs/community/discussions/144793 (Android; also geojson, topojson, stl)
- publisher: GitHub Community
- pub_date: 2022 for the roadmap reply; others not captured
- accessed: 2026-12-31
- confidence: medium
- class: version/compatibility
- evidence: snippet
- quote: "they don't have this scheduled on their roadmap right now"

### A9. Email shows Mermaid as source text

- claim: One project issue lists notification emails among the places where Mermaid does not draw.
- source: https://github.com/Dennis-Otto/repo-blueprint/issues/176
- publisher: individual repository on GitHub
- pub_date: not captured
- accessed: 2026-12-31
- confidence: low (one user, no official source)
- class: behaviour
- evidence: snippet
- quote: "The same happens on every other Markdown renderer outside github.com: [...] notification e-mails"

### A10. Alerts: five kinds, with GitHub's own usage limit

- claim: The kinds are NOTE, TIP, IMPORTANT, WARNING and CAUTION. GitHub advises one or two per article, only when crucial, and never one directly after another.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- evidence: page
- quote: "only when they are crucial for user success and limit them to one or two per article"

### A11. Alerts cannot be nested

- claim: An alert does not work inside another element. This covers lists; the extract does not name `<details>` separately.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high for the rule, medium for `<details>`
- class: limit
- evidence: page
- quote: "Alerts cannot be nested within other elements."

### A12. Colour swatches work only in issues, pull requests and discussions

- claim: A HEX, RGB or HSL value in backticks shows a colour swatch. No space is allowed inside the backticks.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: behaviour
- evidence: page
- quote: "only supported in issues, pull requests, and discussions"

### A13. `<picture>`, task lists, footnotes, emoji codes and hidden comments are supported

- claim: GitHub's basic syntax page documents all five. Footnotes do not work in wikis. An HTML comment is hidden from the rendered text.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: behaviour
- evidence: page
- quote: "The `<picture>` HTML element is supported."

### A14. Sanitizer removes script, inline style, class and id

- claim: GitHub removes `script` tags, inline styles, and `class` and `id` attributes after it converts the Markdown. The page gives these as examples, not as the full list. It does not name inline `<svg>`.
- source: https://github.com/github/markup
- publisher: GitHub
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high for the named items
- class: limit
- evidence: page
- quote: "The HTML is sanitized, aggressively removing things that could harm you and your kin."

### A15. Body limit is 65,536 characters

- claim: The API refuses a longer comment body with an error. Seen in tool bug reports, not in GitHub documentation. One report doubts whether the unit is characters or bytes.
- source: https://www.github.com/mshick/add-pr-comment/issues/93 and https://github.com/orgs/community/discussions/23920 were in the result set; the summary did not tie the quote to one URL
- publisher: open source projects and GitHub Community
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium
- class: limit
- evidence: snippet
- quote: "Body is too long (maximum is 65536 characters)"

## B. How a bot can show an image

### B1. Official upload exists in GitHub CLI

- claim: `--attach` works on `gh issue create|edit|comment` and `gh pr create|edit|comment`. It takes image and media files only and needs push access.
- source: https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: version/compatibility
- evidence: page
- quote: "You need push access to the repository to attach files."

### B2. `--attach` first shipped in gh v2.99.0

- claim: The changelog entry carries the date 2026-09-01 in its URL and names gh v2.99.0.
- source: https://github.blog/changelog/2026-09-01-github-cli-media-in-issues-pull-requests-and-comments
- publisher: GitHub Changelog
- pub_date: 2026-09-01 (from the URL)
- accessed: 2026-12-31
- confidence: medium
- class: version/compatibility
- evidence: snippet (the fetch returned a redirect that was not followed)
- quote: "this shipped in gh v2.99.0"

### B3. A GitHub App token cannot use that upload

- claim: The upload endpoint `uploads.github.com/user-attachments/assets` answers 404 to an installation token (`ghs_`), also with `contents: write`. User-to-server App tokens (`ghu_`) fail too. An OAuth `gho_` token works. The issue is open; the last report quoted is of Dec 29.
- source: https://github.com/cli/cli/issues/14309
- publisher: GitHub CLI repository
- pub_date: 2026-09-01, comments to 2026-12-29
- accessed: 2026-12-31
- confidence: high
- class: limit
- evidence: page
- quote: "This is intended behavior for now, but we may re-evaluate in the future based on demand." (BagToad, Member, Sep 2, 2026)

### B4. A client-side fix is proposed but does not solve it

- claim: PR #14804 would let the server decide which App tokens can attach. A commenter on #14309 got past the client check with it and still got the 404. Merge state not checked.
- source: https://github.com/cli/cli/pull/14804 (snippet); https://github.com/cli/cli/issues/14309 (page)
- publisher: GitHub CLI repository
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium
- class: version/compatibility
- evidence: page and snippet
- quote: "Allow server to arbitrate which GitHub App installation tokens can attach files" (PR title)

### B5. No documented REST endpoint found for attachments

- claim: One search found no GitHub REST endpoint that attaches a file to an issue or comment. The gh-attach project says no official API exists; its text can be older than B1.
- source: https://github.com/Addono/gh-attach/ ; https://github.com/community/community/discussions/46951
- publisher: third-party project; GitHub Community
- pub_date: not captured
- accessed: 2026-12-31
- confidence: medium (absence after one search; REST reference not opened)
- class: limit
- evidence: snippet
- quote: "GitHub doesn't provide an official API for comment attachments on issues and pull requests"

### B6. Option: file committed to the repository

- claim: GitHub documents a relative path for an image in issues, pull requests and comments of the same repository: `../blob/main/assets/images/electrocat.png?raw=true`.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#images
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: pattern
- evidence: page
- quote: `../blob/main/assets/images/electrocat.png?raw=true`

### B7. A committed image in a private repository

- claim: For an image in another, private repository, the documented path works only when the viewer has read access. The note names only the cross-repository rows. That the same-repository row behaves the same is an inference.
- source: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#images
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high for cross-repository, medium for same repository
- class: behaviour
- evidence: page
- quote: "will work for images in a private repository only if the viewer has at least read access to the private repository"

### B8. An assets branch or git ref is the workaround others use

- claim: The author of cli/cli#14309 commits images to a dedicated assets branch and embeds `raw/` URLs. Another project commits screenshots to a git ref when the upload is refused. Others use a bot PAT, S3, or the web upload flow with a bot session token.
- source: https://github.com/cli/cli/issues/14309 (page); https://github.com/shakacode/shaka/pull/1467 (snippet)
- publisher: users on GitHub
- pub_date: 2026-09-01 to 2026-11-01 for the issue comments
- accessed: 2026-12-31
- confidence: high that it is used, medium that it suits a private repository
- class: pattern
- evidence: page and snippet
- quote: none verbatim

### B9. Option: external host, through the Camo proxy

- claim: GitHub proxies external images through Camo. Camo caches them, and cannot load an image from a private network or behind a login. So an external image must be public to show.
- source: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-anonymized-urls
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: behaviour
- evidence: page
- quote: "Camo generates an anonymous URL proxy for each file"

### B10. A Camo URL is not private

- claim: Anyone who gets the anonymized URL can view the image. An external host is thus a leak risk for private content.
- source: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-anonymized-urls
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: limit
- evidence: page
- quote: "Anyone who receives your anonymized URL, directly or indirectly, may view your image or video."

### B11. Uploaded attachments: access and size

- claim: In a private or internal repository, only people with repository access can view an uploaded file. In a public one, no login is needed. Limit: 10 MB for images and GIFs. SVG is an accepted type.
- source: https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/attaching-files
- publisher: GitHub Docs
- pub_date: undated living doc
- accessed: 2026-12-31
- confidence: high
- class: limit
- evidence: page
- quote: "only people with access to the repository can view the uploaded files"

## Leads

- Test in a scratch private repository, posting with an installation token: an `info` Mermaid block, an alert inside `<details>`, a same-repository `?raw=true` image, a `data:` URI and inline `<svg>`. This settles most open items below.
- https://github.com/cli/cli/pull/14804 and #14805: merge state.
- https://github.com/shakacode/shaka/pull/1467: a working git-ref fallback for an App token.
- https://blog.github.com/changelog/2026-09-01-github-cli-media-in-issues-pull-requests-and-comments/: redirect target, not read.
- https://github.com/orgs/community/discussions/148227: App installation token and private attachments (reading).
- https://github.com/orgs/community/discussions/11595 and /27434: latest replies on Mermaid and dark/light images in GitHub Mobile.
- https://github.com/orgs/community/discussions/106690: whether Mermaid link clicks were fixed.

## Looked for, not found

Searched or asked of a page, no answer:

- The Mermaid version GitHub runs today, and whether GitHub changes Mermaid's default limits.
- GitHub's Mermaid dark mode behaviour.
- An official statement on Mermaid in email or in GitHub Mobile.
- What email and GitHub Mobile show for alerts.
- An official document for the 65,536 limit, and its unit.
- The full sanitizer allowlist; github/markup does not give it.
- How long an uploaded attachment lives.
- Image sizing advice; the basic syntax page gives none.

Not researched, budget spent:

- Release assets, Actions artifacts, inline SVG and `data:` URIs as image sources.
- `raw.githubusercontent.com` URLs in a private repository.
- Whether an image link survives deletion of its branch.
- Mermaid: list of supported diagram types on GitHub, HTML labels, font-awesome icons, `init` directives, `accTitle` and `accDescr`.
- `<details>`, tables, `<img width>`, diff blocks, suggestion blocks and math: no page read for these.
- What email and GitHub Mobile show for `<details>`.
