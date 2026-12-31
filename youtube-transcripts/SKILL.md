---
name: youtube-transcripts
description: Use whenever a YouTube URL is shared in a message. Scrape the transcript, summarize what the video covers, and analyze what applies to the current project, the user's other projects, or general workflow and life-optimization patterns. Draft actionable recommendations for the user to approve. Also covers the underlying tech (yt-dlp + youtube_transcript_api) as reference.
---

# YouTube Transcripts: Scrape, Analyze, Recommend

## Setup (once)

```bash
pip install -U youtube-transcript-api yt-dlp
```

The bundled `fetch_transcript.py` needs `youtube-transcript-api` 1.x. `yt-dlp` is used for chapter lists and metadata. Use whichever Python command your system has (`python` or `python3`); the examples below say `python`.

## When to invoke

Any time the user shares a YouTube URL, run this skill. URL formats include:

- `https://youtu.be/VIDEO_ID`
- `https://youtu.be/VIDEO_ID?si=...`
- `https://www.youtube.com/watch?v=VIDEO_ID`
- `https://www.youtube.com/shorts/VIDEO_ID`

If the message is just a URL with no other instruction, run the full workflow below. If the user narrows the scope ("just get me the transcript, I'll analyze it myself" or "summarize only, don't recommend anything"), do that.

---

## Workflow

**Non-video items dropped alongside a video (PDF, docx, tool URL):** treat each as another source and run the SAME Step 3a to 4a analysis on it. Extract PDFs with `pymupdf` or `pypdf` if the Read tool can't render them, docx with `python-docx` (don't name the path variable `docx`; it shadows the import), and live tools or pages with WebFetch. Compare each against the user's real playbooks, just like a transcript.

### 1. Scrape the transcript

Use the bundled helper. It is **cache-first, throttled, and retries with backoff**, so ordinary single-video use won't trip YouTube's per-IP rate block, and a real block ends in a clear message instead of a stack trace:

```bash
python ~/.claude/skills/youtube-transcripts/fetch_transcript.py "<video-id-or-URL>" --print
```

- Writes the transcript to `yt_<id>.txt` in the cache folder (`$YT_CACHE_DIR` if set, otherwise your OS temp folder) and prints a `RESULT:` status line with the path. `--print` also dumps the text to stdout; leave it off for a long transcript and `Read` the cache file instead (better for transcripts over ~10K tokens).
- Cache-first: a video fetched before returns instantly with no network call (`RESULT: cached`). Accepts a bare id or any URL form (youtu.be, watch?v=, shorts, embed).

**If it returns `RESULT: error | kind=IpBlocked`**, YouTube has rate-blocked this IP (too many scrapes in a short window). It's temporary (about 30 to 60 minutes), not a ban. Recovery, in order: (a) wait it out; (b) switch the exit IP (phone hotspot, or restart a dynamic-IP router; a datacenter VPN usually won't help because YouTube pre-blocks those); (c) use a rotating residential proxy: set `YT_WEBSHARE_USER` + `YT_WEBSHARE_PASS` (Webshare has a free tier), or `YT_PROXY_HTTP` / `YT_PROXY_HTTPS` for any other proxy, in the environment or in a KEY=VALUE file named by `YT_ENV_FILE`. The helper uses it automatically; it's off by default. While blocked, `yt-dlp --dump-json` metadata (title, uploader, description) usually still works. Use it to identify the video, but do NOT guess the video's substance from the title or description. Say the transcript is unavailable and offer to retry or take manual notes.

If the transcript is genuinely unavailable (captions off, region-blocked, private), say so directly. Do NOT guess what the video is about from the URL, title, or thumbnail. Offer WebSearch or manual notes as fallbacks.

Raw one-liner (fallback if the helper is missing):

```bash
python -c "
from youtube_transcript_api import YouTubeTranscriptApi
api = YouTubeTranscriptApi()
t = api.fetch('VIDEO_ID')
text = ' '.join(s.text for s in t)
print(f'LENGTH: {len(text)} chars, {len(text.split())} words')
print('---')
print(text)
"
```

### 1a. Long or dense videos: go CHAPTER BY CHAPTER (required for 3+ hour videos)

A single whole-transcript pass over a multi-hour video squeezes it down to a few highlights and drops the long tail. The fix is to shrink the unit: run the 3a inventory per chapter.

**When to use chapter mode:** the video is **3+ hours OR the transcript is over ~40K words**, OR the video is chaptered and covers many distinct topics, OR the user asks to go "chapter by chapter" / "section by section" / "one at a time". On a long video, when in doubt, offer it.

**How:**
1. **Pull the chapter list and timestamps** from yt-dlp:
   ```bash
   python -m yt_dlp --dump-json --skip-download "<URL>" | python -c "import sys,json; d=json.load(sys.stdin); [print(f\"{c['start_time']:.0f}s  {c['title']}\") for c in d.get('chapters') or []]"
   ```
   If the video has NO chapters, fall back to fixed 15 to 20 minute windows (or 4K to 6K-word slices) and label them yourself.
2. **Get a TIMESTAMPED transcript** so you can slice it. The raw segments carry `.start` seconds. Write one `[MM:SS] text` line per segment to a cache file, then slice each chapter by its start and end seconds (grep or sed by the `[MM:` minute range). The user may ask to start partway in (for example "from 2:03:00"); filter segments to `start >= that` and note where you began.
3. **Process one chapter at a time**: run the Step 3a inventory on that chapter's text only, then the Step 4 tiers for it. Deliver that chapter, then wait. Batching every chapter into one reply brings back the compression this mode exists to prevent.
4. **Track coverage**: say which chapter you're on out of the total (for example "ch. 24 of 35") so a long walkthrough can resume cleanly after a compact or handoff. Keep using the same `yt_<id>.txt` cache file (or a `_from<sec>.txt` variant when starting partway in).

For a long (but not multi-hour) video, do the 3a inventory in labeled passes rather than one sweep.

### 2. Read current project context (fast, targeted)

Before analyzing, check what's already in the user's world so the recommendations aren't generic or duplicates:

- **Project `CLAUDE.md`** (at the current project root): purpose, folder tree, rules, active work
- **Global `CLAUDE.md`** (`~/.claude/CLAUDE.md`): preferences and the list of the user's other projects
- **Memory index** at `~/.claude/projects/<project-slug>/memory/MEMORY.md`: lasting decisions, rules, "ruled out" items
- **Topic-specific notes** only when the video clearly maps to one (a cold-email video means reading the project's outreach notes and templates; an SEO video means reading its SEO playbook)
- **If the video describes a SYSTEM or workflow** (a daily routine, a memory or notes setup, an agent or automation, a content pipeline) **and the user may already have one, read its ACTUAL implementation**: the spec AND the code, not just a one-line summary in memory. You can't do the 4a comparison against a system you've only read the description of.

Read enough to know the project's state. Don't over-read.

### 2a. Topic search BEFORE any verdict (required)

Reading CLAUDE.md and the memory index isn't enough, because an index usually shows only recent items. Skipping this step leads to judging a video cold when the project already has a plan or a note on that exact topic.

1. Pull the video's key nouns (tool name, topic, method) and grep them across the memory folder (the index files and the memory files), plus the project's brainstorm, notes, strategy, status, and todo files.
2. If there's a hit, READ it and judge the video against it. Report what's NEW versus what the doc already says. Add to that existing doc; never start a parallel one.
3. **Second-sighting rule:** if this topic already has a memory note, or this is the 2nd+ video on it in the conversation, go straight to the deep look (4a) and the code sweep (4b). A repeat topic is a priority signal, not a reason to skim.

### 3. Summarize the video

2 to 4 sentences. Name the creator if you can tell who it is. Identify the actual thesis, not just the topic. Call out vendor pitches and product upsells up front so they're kept separate from the real content.

**For any tool or product the video names, WebSearch it before Step 4:** does it exist, what does it cost, is there a free tier, and is there any independent source. Label each claim `verified` or `promoter-only`. The transcript alone never proves existence or price.

### 3a. Build the raw extraction inventory FIRST (before any filtering)

Filtering while reading is how detail gets lost. This pass is unfiltered; relevance is judged in Step 4.

Go through the transcript start to finish and list EVERY concrete unit the video contains, with its specifics attached:
- every distinct tactic, offer, framework, structure, or play
- every number: price, percentage, fee structure, timeframe, result or case-study figure
- every named example, script, or exact phrasing worth keeping
- every "why it works", mechanism, or rule of thumb the creator states
- every reframe (selling X as Y), and every warning ("don't do this because...")

Rules for this pass:
- **No relevance filtering yet.** If the video says it, it goes on the list. You decide what's useful in Step 4, not here.
- **If the video LISTS things** (a "52 offers", "10 tactics", "top 7 tools" video), **treat each item as its own line.** Never collapse a list into a genre summary like "he covers cold-email offers". N items in the video means N items in your inventory (group only truly identical ones).
- The inventory is raw notes, not prose. Terse bullets are fine, and it can be long. A dense tactical video produces a long inventory, and that's correct.
- **Don't forget the frameworks.** In a how-to, offer, or tactics video, the recurring PRINCIPLES the creator states (the sorting rules, the psychology, the "why this works") are usually worth more than any single item, and they're the easiest thing to skip because they're said in passing between examples. Pull them out explicitly.

**Write the inventory to a scratch file** (your session scratchpad, or `yt_<id>_inventory.md` next to the cached transcript) as terse bullets, and cite its path and line count in the answer. An inventory that only lived in your head doesn't count.

Only after the inventory is complete do you move to Step 4 and test each line against the user's world.

### 3b. Build or demo videos: explain the build FIRST

If the video shows someone BUILDING something (an app, agent, automation, site), the reply opens with the build itself, before any tiers:
1. The process, step by step (how they planned it, what they reused, the prompt, how long it ran).
2. A stack table: piece / copied from / service used / how it's wired into the build. Whether a piece is paid is a fact in the table, never a reason to drop a row.
3. What they tested at the end and what actually worked.
4. The ideas that transfer.
Only after that: the applicability tiers. Earlier "don't switch tools" decisions are context to mention, not a filter that empties the answer. A user who shares a build video usually wants to know what was built and with what, not a verdict on cost.

### 4. Analyze applicability honestly: five tiers

**Steelman first.** Before placing anything in a tier, write 2 or 3 lines making the STRONGEST case that this video matters to the user's current project or other work. Only then apply skepticism.

**Split the claims from the mechanism.** Discount the promoter's numbers (unverified cost, speed, revenue claims), never the mechanism they demonstrate. A mechanism that would help even if the numbers are half true goes into a test plan (the cheapest experiment that would verify it), not into "skip."

Analyze at the level of details, not the thesis. Test each concrete specific (tactics, numbers, sequences, frameworks, scripts, tools, phrasings) against the user's real world, reading the actual files or systems a detail touches when that's what it takes to judge (method in 4a). After that look, "nothing actionable here" is a fine conclusion.

Work from your Step 3a inventory. Every line in it gets placed in one of these tiers (including the two skip tiers), so nothing silently disappears.

For each takeaway, place it in one of these:

- **Directly applicable to the current project**: a method, framework, tool, or tactic that maps to current project files or workflows. Name specific files where you can.
- **Applicable to the user's other projects**: check against the other projects listed in the global CLAUDE.md. If the video fits a different project better than the current one, say which.
- **Global / workflow / life optimization**: productivity patterns, thinking frameworks, health or habit ideas, automation tactics that apply beyond one project.
- **Interesting but not actionable**: worth knowing as context, no action.
- **Skip / ruled out**: REQUIRES a named reason, either a specific standing rule it breaks (cite the rule) or a specific reason the mechanism doesn't fit the user's work. "The promoter is self-interested" or "the numbers are unverified" is NOT a reason to skip. Examples: it breaks a standing rule (ringless voicemail can violate the TCPA; a rule against paying for a platform before there's revenue to cover it).

Check against existing memory and "ruled out" lists. Don't propose something already rejected. If the video is pitching it, note the conflict and skip.

### 4a. The deep-look method (every video; overlap is the sharpest case)

When the video describes a system, workflow, or tool that OVERLAPS something the user already has (a morning briefing, a memory system, an agent setup, a playbook), do NOT stop at "already covered." Overlap is the signal to go deeper:

1. Name the specific existing thing it overlaps (the file, agent, or system).
2. READ that actual implementation: the real spec AND code, not a one-line summary. You can't compare against a system you've only read the description of.
3. Compare feature by feature: list what the video's version does that the user's does NOT, and for each gap ask "could mine adopt or ADD this?" Note rough effort and where the change would land.
4. Only after that comparison, decide. "The user already has a briefing" is never the conclusion; "theirs has X, mine lacks it, and X is or isn't worth adding because..." is.

When most of a creator's system is already covered, don't re-import the whole thing, but find the missing piece by reading and comparing, not by assuming it away. Skip only after you've actually looked.

### 4b. Code sweep for tools and techniques

When the video introduces a CAPABILITY (a classifier, scraper, workflow pattern, prompt technique, data source, MCP tool) rather than a one-off tactic, don't judge fit from memory of what the user's systems do. Launch an Explore agent (very thorough, read-only) to list every place in the current repo and the user's sibling projects (agents, prompts, scripts, automations, evals) where that SHAPE of work already happens. For each site: file and line, what the step is, whether it's already deterministic code or an LLM call, rough volume, and the cost of a wrong answer. Spot-check 3+ of its claims in the code before repeating them. A sweep like this often turns a "skip" into a ranked list of real places the technique would help. An Explore agent is preferred; a direct sweep is fine if it covers the same ground. **List what you did NOT sweep.** Also look for existing labeled data that could serve as a test set (eval traces, logs of past decisions) and note any tooling a test would need that doesn't exist yet.

### 5. Draft recommendations; don't execute

Give 1 to 5 specific, actionable recommendations. Each one names:
- The exact change to make
- The exact file, memory, or location where it would land

Examples:
- "Add a 'From [Creator] video' section to `notes/strategy.md` summarizing the framework"
- "Add a services-page rework to the project's TODO file"
- "Save a project memory at `~/.claude/projects/<project-slug>/memory/project_XYZ.md`"
- "Skip: breaks the no-paid-tools-before-revenue rule ($500/mo tool with no free tier)"

**Before recommending a NEW doc, file, or section, search the repo for an existing doc that already covers it** (Grep, Glob, Read the likely folder). Prefer improving the existing doc over creating a parallel one. The most common failure here is proposing a new doc that duplicates an existing playbook, then finding out the existing one already covered it better. Check before you propose the new-doc path, not after the user approves it.

**Wait for the user's approval before making repo edits or writing memories.** If they say "yes, do all of it" or name specific recommendations, do those. If they decline or redirect, do nothing destructive.

**After any memory, index, or doc write, verify it with Grep** before trusting it. If your Write/Edit tools are blocked in some folder (for example inside `~/.claude`), a tiny Python script doing `pathlib.Path(target).write_text(...)` or a read-replace-write with `assert s.count(anchor) == 1` works. When building index lines in such a script, make newlines with `chr(10)` rather than a `\\n` literal, or you may write a literal backslash-n into the file.

---

## Output format

**Depth beats brevity.** Brevity styles (terse replies, "no recap" rules) control FORMAT only: action first, headers, numbered steps, no filler. They NEVER cap how much usable content you deliver. In this skill specifically:
- Every inventory line that maps to the user's world gets written out WITH its specifics (numbers, scripts, exact phrasing, examples, the mechanism), not squashed into a one-line teaser. "Three funnel levels (search / case study / next step)" is the failure; spelling out each level, what goes in it, and which of the user's real topics fill it is the job.
- **Apply the framework, don't just name it.** When the video teaches a method that fits an existing plan (a content funnel, a topic-research method, an outreach script, an offer structure), produce the worked application on the user's real material: map their actual FAQs, clients, and services into it, draft the topic list, adapt the script to their voice and offers, and pull real data where it's cheap (a quick yt-dlp check of view counts, for example). "Add a section noting X" is a weak recommendation; "here is X applied to your project, ready to drop into <file>" is the bar.
- Before proposing a doc edit, draft the substance in the reply so the user approves CONTENT, not a one-line description of content. Approved edits land at that same depth.
- No 5-item cap on what you found. Rank it (do now / later), but don't drop it.

Keep the response structured. Template:

```
## What the video is
[2-4 sentences: creator, thesis, any obvious vendor hooks]

## Applicability

**Steelman + claims vs mechanism:**
[Strongest case it matters; which claims are discounted, which mechanism is kept]

**Directly applicable to [current project]:**
[Bullet list or "Nothing material"]

**Other projects:**
[Which project and why, or "Nothing material"]

**Global / workflow:**
[Cross-project patterns, or "Nothing material"]

**Skip / ruled out:**
[What's in the video but not for you, with the reason]

## Not checked
[What I did not read, sweep, or verify]

## Recommendations (draft, awaiting approval)
- [ ] [Specific action] -> [file/location]
- [ ] ...

Want me to do these?
```

**Depth check (run first):** count the inventory lines you placed in the three applicable tiers. If the reply spends one line or less on most of them, or a fitting framework was named but never applied to the user's real material, you compressed. Expand before sending.

**Pre-send check:** if the draft headline says "skip", "nothing", or "no action", STOP. Confirm you ran 2a (topic search), the steelman, and (for a tool or technique) 4b. A no-action verdict is allowed only after those ran and you can name the specific rule or fit reason.

If a video genuinely has nothing actionable, say so plainly: "Nothing material from this one. The creator is pitching X, you already have Y, skip." Don't manufacture relevance.

---

## Honesty constraints

- **Never invent content.** If a passage is unclear in the transcript, say so; don't fill gaps with plausible-sounding claims.
- **Never invent sources.** Quote or summarize only what the transcript actually says.
- **Flag rule conflicts.** If a recommendation would contradict existing project memory or ruled-out lists, surface the conflict rather than quietly working around it.
- **Vendor pitches earn skepticism.** Take the framework, ignore the upsell. Videos from creators selling expensive tools, communities, or courses are often a small amount of useful framework and a lot of self-promotion; isolate the useful part. Skepticism applies to the NUMBERS and the upsell, never to the demonstrated mechanism (see Step 4).
- **Completeness before you send.** Every line of the 3a inventory either landed in a tier or was consciously skipped. If the video listed N items, address N.
- **Plain English.** Avoid filler words like "pivotal", "testament", "landscape", "tapestry", "showcases".

---

## Technical reference: transcript scraping

### Single video (main use)

Prefer the bundled `fetch_transcript.py` helper (cache-first, throttle, retry, optional proxy; see Workflow step 1). The raw API underneath it:

```python
from youtube_transcript_api import YouTubeTranscriptApi
api = YouTubeTranscriptApi()  # instantiate: v1.x API change
t = api.fetch(video_id)
text = ' '.join(s.text for s in t)
```

Proxy (rotating residential, to get around an IP block). The helper wires this from env automatically:

```python
from youtube_transcript_api.proxies import WebshareProxyConfig
api = YouTubeTranscriptApi(proxy_config=WebshareProxyConfig(proxy_username=USER, proxy_password=PW))
```

### Parallel (bulk, ~60 videos in ~60s)

```python
from youtube_transcript_api import YouTubeTranscriptApi
from concurrent.futures import ThreadPoolExecutor, as_completed

api = YouTubeTranscriptApi()

def get_transcript(vid_id):
    try:
        t = api.fetch(vid_id)
        return vid_id, " ".join(s.text for s in t), None
    except Exception as e:
        return vid_id, None, str(e)

results = {}
with ThreadPoolExecutor(max_workers=8) as ex:
    futures = {ex.submit(get_transcript, vid): vid for vid in video_ids}
    for f in as_completed(futures):
        vid_id, text, err = f.result()
        if text:
            results[vid_id] = text
```

Bulk pulls are the fastest way to trip the rate block. Keep worker counts modest, or use a proxy.

### Channel video list (IDs + titles)

```python
import subprocess, json, sys

result = subprocess.run(
    [sys.executable, "-m", "yt_dlp", "--dump-single-json", "--flat-playlist",
     "https://www.youtube.com/@handle/videos"],
    capture_output=True, text=True
)
data = json.loads(result.stdout)
entries = data.get('entries', [])
# Each entry: id, title, timestamp (often None), duration
```

Calling `python -m yt_dlp` works even when the `yt-dlp` command isn't on PATH.

### Upload dates (when needed)

Flat-playlist doesn't give dates reliably. Per-video fetch:

```python
result = subprocess.run(
    [sys.executable, "-m", "yt_dlp", "--dump-json", "--skip-download",
     f"https://www.youtube.com/watch?v={vid_id}"],
    capture_output=True, text=True
)
data = json.loads(result.stdout)
upload_date = data.get("upload_date")  # e.g. "20260414"
```

For date-filtered channel pulls: `--dateafter YYYYMMDD` without `--flat-playlist` (slow: one HTTP request per video).

### Bulk summarization

For 20+ videos at once, either read the transcripts into Claude's context directly (fits ~50 short videos) or send a subagent a JSON transcript file and a summary prompt. Small local models tend to be slow and time out on this.

For the single-video analyze-and-recommend workflow above, just do it inline; no subagent needed.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `yt-dlp` not found | Use `python -m yt_dlp` |
| `python` not found (or the Windows Store alias opens) | Use whichever command your system has: `python`, `python3`, or `py` |
| `YouTubeTranscriptApi.get_transcript(id)` (old API) | `api = YouTubeTranscriptApi(); api.fetch(id)` |
| `ImportError: IpBlocked` | Old library version. `pip install -U youtube-transcript-api` |
| Expecting dates from flat-playlist | Dates come back None; use per-video metadata or skip |
| Can't find the cached transcript | The `RESULT:` line prints the full path. Set `YT_CACHE_DIR` for a fixed location |
| On Windows, Python `open('/c/tmp/...')` writes to the wrong place | A leading `/c/` in a Python path resolves to `C:\c\tmp`, not the Git Bash mount. Use `C:/tmp/...` in Python |
| `IpBlocked` / HTTP 429 on fetch | Per-IP rate block from too many scrapes; the helper retries and fails cleanly. Recover: wait 30 to 60 min, switch IP (hotspot), or set `YT_WEBSHARE_USER`/`YT_WEBSHARE_PASS` for a rotating proxy |
