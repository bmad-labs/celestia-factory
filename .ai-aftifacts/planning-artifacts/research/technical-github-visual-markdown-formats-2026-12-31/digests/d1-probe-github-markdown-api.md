# Own test: GitHub's Markdown API

- What: one test text sent to `POST https://api.github.com/markdown` with `mode: gfm`, no login. The service returns HTML and stores nothing.
- When: 2026-12-31. Class: behaviour. Confidence: high for what the service returns.
- Limit: the service does not draw Mermaid (it returns the block as code), so it says nothing about Mermaid. It is not a posted comment.

| Item | Result |
| --- | --- |
| Alert inside `<details>` | Not an alert: a plain quote that shows the text `[!NOTE]` |
| Alert inside a list | Not an alert: a plain quote that shows the text `[!TIP]` |
| Alert at the left margin (format 3) | Alert box |
| Inline `<svg>` | Removed |
| `data:` image | The address is removed; only the alternative text stays |
| `style`, `class` | Removed. `id` stays, with the prefix `user-content-` |
| `width`, `align` in a table; `width` on `<img>` | Kept |
| `<kbd>`, `<sub>`, task list, `diff` block, colour swatch | Work |

## Test text

`````markdown
<details>
<summary>Closed</summary>

> [!NOTE]
> alert in details

```mermaid
flowchart LR
  a["x"] --> b["y"]
```

</details>

- item
  > [!TIP]
  > alert in list

<svg width="10"><circle r="4"/></svg>

<img src="data:image/png;base64,iVBORw0KGgo=" alt="data" width="20">

<span style="color:red" class="x" id="y">styled</span> <kbd>K</kbd> <sub>s</sub>

<table><tr><td width="50%" align="center">cell</td></tr></table>

`#ff0000`

- [x] one
- [ ] two

```diff
- a
+ b
```
`````

## Answer

`````html
<details>
<summary>Closed</summary>
<blockquote>
<p>[!NOTE]<br>
alert in details</p>
</blockquote>
<div class="highlight highlight-source-mermaid"><pre class="notranslate"><span class="pl-k">flowchart</span> <span class="pl-c1">LR</span>
  <span class="pl-ent">a</span><span class="pl-s"><span class="pl-pds"><span class="pl-sg">[</span></span><span class="pl-s"><span class="pl-pds">"</span>x<span class="pl-pds">"</span></span><span class="pl-pds"><span class="pl-sg">]</span></span></span> <span class="pl-k">--&gt;</span> <span class="pl-ent">b</span><span class="pl-s"><span class="pl-pds"><span class="pl-sg">[</span></span><span class="pl-s"><span class="pl-pds">"</span>y<span class="pl-pds">"</span></span><span class="pl-pds"><span class="pl-sg">]</span></span></span></pre></div>
</details>
<ul>
<li>item
<blockquote>
<p>[!TIP]<br>
alert in list</p>
</blockquote>
</li>
</ul>
<p></p>
<p><a target="_blank" rel="noopener noreferrer" href=""><img alt="data" width="20" style="max-width: 100%;"></a></p>
<p><span id="user-content-y">styled</span> <kbd>K</kbd> <sub>s</sub></p>
<markdown-accessiblity-table><table role="table"><tbody><tr><td width="50%" align="center">cell</td></tr></tbody></table></markdown-accessiblity-table>
<p><code class="notranslate">#ff0000<span class="ml-1 d-inline-block border circle color-border-subtle" style="background-color: #ff0000; height: 8px; width: 8px;"></span></code></p>
<ul class="contains-task-list">
<li class="task-list-item"><input type="checkbox" id="" disabled="" class="task-list-item-checkbox" aria-label="Completed task" checked=""> one</li>
<li class="task-list-item"><input type="checkbox" id="" disabled="" class="task-list-item-checkbox" aria-label="Incomplete task"> two</li>
</ul>
<div class="highlight highlight-source-diff"><pre class="notranslate"><span class="pl-md"><span class="pl-md">-</span> a</span>
<span class="pl-mi1"><span class="pl-mi1">+</span> b</span></pre></div>
`````
