# Digest: rendering on GitHub, round 2 (gaps)

Decision served: which formats, pictures and rules an automated GitHub App uses in PR descriptions, comments and issues.

How to read the marks:

- **Read**: the page was fetched. The fetch tool returns extracts, not the full page, so a quote can be a fragment.
- **Snippet**: seen only in a search result summary. The page was not opened.
- **Inference**: my conclusion from the named sources. No source states it.

All sources accessed 2026-12-31.

## 1. `<details>`

### C1. `<details>` is documented, and `open` makes it start expanded

- Source: https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/organizing-information-with-collapsed-sections
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high. Class: behaviour
- Quote: "Optionally, to make the section display as open by default, add the `open` attribute to the `<details>` tag:"

### C2. Any Markdown can go in the block; the example names a header, text, an image and a code block

- Source: same page as C1
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high for text, image, code block, header. The page does not mention tables or Mermaid. Class: behaviour
- Quote: "Any Markdown within the `<details>` block will be collapsed until the reader clicks"

### C3. The docs page states no blank-line rule; the GFM spec does

- Source: https://github.github.com/gfm/ (HTML blocks, start condition 6)
- Publisher: GitHub (GFM spec). pub_date: not captured
- Mark: Read, first 100,000 characters only. Confidence: high that a blank line ends an HTML block and lets Markdown start. Medium that `details` is in the condition 6 tag list, because the extract showed only the start of the list. Class: behaviour
- Quote: "line is followed by a blank line." and "simply separate the Markdown from the HTML using blank lines:"
- Rule (inference): put a blank line after `</summary>` and before `</details>`.

### C4. Mermaid in a closed `<details>` broke on GitLab; no GitHub evidence either way

- Source: https://gitlab.com/gitlab-org/gitlab/-/merge_requests/23662 (GitLab), https://saswatpadhi.github.io/blog/2024_01_mermaidjs-setup/ (blog, Firefox only)
- Publisher: GitLab; personal blog. pub_date: not captured; 2024-01 from the blog URL
- Mark: Snippet. Confidence: medium for GitLab; none for GitHub. Class: behaviour
- Quote (summary of the merge request): rendered while collapsed, diagrams "had a computed width/height 0" and fell to the default 16x16 SVG size. This wording comes from the search summary, not from the page.
- Safe rule (inference): keep an important diagram outside a closed `<details>`, or test one on GitHub first.

## 2. HTML allow-list

### C5. GitHub strips script tags, inline styles, `class` and `id`

- Source: https://raw.githubusercontent.com/github/markup/master/README.md
- Publisher: GitHub (github/markup). pub_date: undated living doc
- Mark: Read. Confidence: high. The README gives examples, not a full list. Class: behaviour
- Quote: "aggressively removing things that could harm you and your kin" ... "`script` tags, inline-styles, and `class` or `id` attributes."

### C6. The html-pipeline default allow-list keeps the tags this decision needs

- Source: https://raw.githubusercontent.com/gjtorikian/html-pipeline/main/lib/html_pipeline/sanitization_filter.rb
- Publisher: html-pipeline project (gjtorikian). pub_date: undated, `main` branch
- Mark: Read. Confidence: high for the library; medium for github.com. No source read says that github.com runs this exact list. Class: behaviour

| Item | In the library list |
| --- | --- |
| `details`, `summary`, `table`, `thead`, `tbody`, `tr`, `td`, `th`, `br`, `sub`, `sup`, `kbd`, `picture`, `source`, `img`, `div`, `span` | Kept |
| `width`, `height`, `align`, `valign`, `colspan`, `rowspan`, `alt`, `title`, `open` | Kept on every element |
| `srcset` on `source`; `media` | Kept |
| `style`, `class` | Not in the list |
| `svg` and its child tags | Not in the list |
| `data:` URI in `img src` | Not allowed: only `http`, `https`, relative |

- Quote: `"src" => ["http", "https", :relative].freeze`

### C7. `<picture>`, `<sub>` and `<sup>` are documented by GitHub

- Source: https://raw.githubusercontent.com/github/docs/main/content/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax.md
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high. Class: behaviour
- Quote: "The `<picture>` HTML element is supported." and "subscript, or superscript text in comment fields and `.md` files."

## 3. Other formats

### C8. Colour swatches in backticks render only in issues, pull requests and discussions

- Source: same page as C7
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high. Class: version/compatibility
- Quote: "The visualization of the color is only supported in issues, pull requests, and discussions."

### C9. Footnotes work outside wikis, and always render at the bottom

- Source: same page as C7
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high for the wiki limit; medium for comments, which the extract does not name. Class: behaviour
- Quote: "Footnotes are not supported in wikis." and "The position of a footnote in your Markdown does not influence where the footnote will be rendered."

### C10. A task list item that starts with a parenthesis needs an escape

- Source: same page as C7
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high. Class: behaviour
- Quote: "If a task list item description begins with a parenthesis, you'll need to escape it with"

### C11. Diagrams render in issues, discussions, pull requests, wikis and Markdown files

- Source: https://raw.githubusercontent.com/github/docs/main/content/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams.md
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high for Mermaid; medium that the sentence covers geoJSON, topoJSON and STL equally. Class: version/compatibility
- Quote: "Diagram rendering is available in" (the list of places was paraphrased by the fetch tool)
- Limit on the same page: geoJSON and topoJSON maps are "not available on subdomains of" the data residency site (`ghe.com`).

## 4. Mermaid

### C12. Defaults: `maxTextSize` 50,000 and `maxEdges` 5,000, not 500

- Source: https://mermaid.js.org/config/schema-docs/config.html ; https://github.com/mermaid-js/mermaid/blob/develop/packages/core/src/config/generated/defaults.ts (through Context7)
- Publisher: Mermaid. pub_date: undated living docs; the second source is labelled v13 on the `develop` branch
- Mark: Read. Confidence: high for current Mermaid docs; low for GitHub, because GitHub's Mermaid version and its own settings are unknown. Class: limit
- Quote: "maxTextSize number default: 50000 initialize() only" and "maxEdges integer default: 5000 initialize() only"
- Contradiction: the brief gives 500 edges. An older Mermaid version can have that value; no source read here shows it. Plan for the lower number (inference).

### C13. A diagram cannot raise these limits itself

- Source: same pages as C12
- Publisher: Mermaid. pub_date: undated living docs
- Mark: Read. Confidence: high. Class: limit
- Quote: "This option controls which currentConfig keys are considered secure and can only be changed via call to mermaid.initialize." The list holds `secure`, `securityLevel`, `startOnLoad`, `maxTextSize`, `suppressErrorRendering`, `maxEdges`.
- `theme` is not in that list. Its default is `default`.

### C14. `accTitle` and `accDescr` give the diagram an accessible title and description

- Source: https://github.com/mermaid-js/mermaid/blob/develop/packages/docs/intro/syntax-reference.md (through Context7)
- Publisher: Mermaid. pub_date: undated, `develop` branch
- Mark: Read. Confidence: high for Mermaid; not tested on GitHub. Class: pattern
- Quote: "Add `accTitle` and `accDescr` inside a diagram to emit `<title>` and `<desc>` wired via `aria-labelledby` and `aria-describedby`"
- Do not use them in `mindmap` or `ishikawa`: "those lines are read as diagram text." In `kanban`, Mermaid 12 also read them as items; v13 changes this (https://github.com/mermaid-js/mermaid/blob/develop/v13/docs/migration/220-kanban.md).

### C15. A light `fill` without `color` makes labels hard to read in dark mode

- Source: https://github.com/get-bb/bb/issues/8723 ; https://github.com/dkoenawan/compass-labs/issues/66 ; https://github.com/labenni-consulting/difference/pull/6 ; https://github.com/mitchross/talos-argocd-proxmox/pull/4079
- Publisher: independent projects. pub_date: not captured
- Mark: Snippet. Confidence: medium; several independent reports agree, no GitHub or Mermaid doc read. get-bb/bb reports its own app, not github.com. Class: pattern
- Quote (issue title): "Delta classDefs have no text color, so diagrams are unreadable in dark mode"
- Fixes reported: set an explicit `color:` in every `classDef` that sets `fill:`; or use a semi-transparent fill and set no `color:`.

### C16. GitHub app showed raw Mermaid code in January 2024; current state unknown

- Source: https://github.com/github/markup/issues/1771
- Publisher: GitHub user report. pub_date: 2024-01-29
- Mark: Read. Confidence: medium for 2024; none for 2026. Closed after a stale-bot message (2024-06-21), with no staff answer and no fix note. The report says "GitHub app"; it does not say "mobile". Class: version/compatibility
- Quote: "Instead of displaying the diagrams, the app shows only the raw Mermaid code."
- Weak counter-sign (snippet): labenni-consulting/difference PR 6 says its Mermaid fix was tested in GitHub dark mode on web and mobile. It can mean a mobile browser.
- Safe rule (inference): state the diagram's point in one text sentence beside it.

## 5. Images from a bot

### C17. The `?raw=true` form is documented for issues, pull requests and comments of the same repository

- Source: same page as C7
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high for the form; the page does not name comments posted through the API. Class: pattern
- Quote: "In issues, pull requests and comments of the repository | `../blob/main/assets/images/electrocat.png?raw=true`"

### C18. In a private repository the image shows only to a viewer with read access

- Source: same page as C7
- Publisher: GitHub Docs. pub_date: undated living doc
- Mark: Read. Confidence: high. Class: behaviour
- Quote: "will work for images in a private repository only if the viewer has at least read access"

### C19. A `raw.githubusercontent.com` link is not a durable image link for a private repository

- Source: https://github.com/orgs/community/discussions/23385
- Publisher: GitHub Community; users only, no staff answer. pub_date: 2021-07 to 2023-12
- Mark: Read. Confidence: medium. The thread is about a README. Class: behaviour
- Quote: "the URL includes an automatic token (not a PAT) that allows access _temporarily_." (2023-06-17)
- Never put a personal access token in an image URL; anybody who can read the text can read the token.

### C20. Email from a private repository can show no attachment images

- Source: https://github.com/orgs/community/discussions/54551 ; related: https://github.blog/changelog/2023-05-08-more-secure-private-attachments
- Publisher: GitHub Community; GitHub Changelog. pub_date: 2023
- Mark: Snippet. Confidence: low to medium; a user's note from 2023. Class: behaviour
- Quote (from the search summary): "email notifications sent from private repositories will no longer display images"

## 6. Body limit

### C21. Issue and PR bodies: 65,536 characters by test, not by official docs

- Source: https://github.com/dead-claudia/github-limits
- Publisher: community repository. pub_date: undated; copyright line says 2024
- Mark: Read. Confidence: medium to high; tested by the author. Class: limit
- Quote: "Max length: 65536 codepoints" (issue description and PR body). The PR value "was verified by making PATCH requests to `/repos/{owner}/{repo}/pulls/{pull_number}`".

### C22. Comment bodies: sources disagree on the unit

- Source: https://github.com/dead-claudia/github-limits (Read); https://github.com/mshick/add-pr-comment/issues/93 (Snippet)
- Publisher: community repository; user report. pub_date: undated
- Mark: Read and Snippet. Confidence: medium. Class: limit
- Quote: "Max length: 262144 bytes (65536-262144 characters depending on UTF8-encoded size)"; the API error seen by users is "Body is too long (maximum is 65536 characters)".
- Safe rule (inference): keep every body below 65,536 characters. That satisfies both readings, because a UTF-8 character has at most 4 bytes and 65,536 x 4 = 262,144.

## Leads

- GFM spec from character 100,000: section "Disallowed Raw HTML (extension)", the exact tagfilter list. https://github.github.com/gfm/
- Post one test comment through the App to a scratch repository. It settles in one step what the web did not: `info` version, Mermaid in a closed `<details>`, each diagram type, `data:` image, release asset image, and the mobile app.
- https://github.com/orgs/community/discussions/54551 for images in private repositories and in email.
- https://github.com/github/rest-api-description/issues/5399 on characters against bytes in API limits (check runs).
- https://github.com/mitchross/talos-argocd-proxmox/pull/4079 for the semi-transparent fill pattern.

## Looked for, not found

- Current GitHub Mermaid version reported in 2026. One search gave only news about Mermaid itself.
- An official GitHub statement on the 65,536 limit.
- A GitHub-specific report, or fix, for Mermaid in a closed `<details>`.
- Current Mermaid state in GitHub Mobile.
- Direct evidence for a release asset URL as an image in a private repository.

## Not researched (budget spent)

- Which Mermaid diagram types work on GitHub now (timeline, quadrant, xychart, sankey, architecture, kanban and others).
- `%%{init}%%` theme on GitHub, `<br/>` in labels, click links, icons.
- Mermaid in email.
- Docs pages for tables, task list progress count, `diff` fences, `suggestion` blocks and math.
- Actions artifact as an image source.
