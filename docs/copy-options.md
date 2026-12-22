# Site copy options (draft, nothing live changed)

Positioning line (from Noah): **production support for AI agents and automations**

## Current copy (read from the repo, 2026-12-22)

- Home headline: "Complete solutions for small businesses. Specializing in lead generation."
- Home subhead: "I'm Noah. I build tools for contractors and trades out of public data nobody is looking at, prove them on real jobs, and show the whole build on YouTube."
- Home buttons: "Watch the builds" (primary), "Get one for your business" (ghost).
- /offer: h1 "Estimate requests from homeowners in your territory this winter." The lede is filled in by `assets/offer.js` from `data/offer.json`. The page has no static intro paragraph.
- /towns: lede "We sell jobs, not leads. So we check the public record on every home in a town, and only the homes that look like real siding work get mailed. Here is what that looks like, town by town." plus "Counts only. No addresses, no names, nothing below the town."
- /jobs: h1 "Quiet Corner Job Board", subtitle "Quiet Corner homes that are due for exterior work · built by Survives Production · drag a slider, flip a filter — the ranking re-sorts live, right here in the browser."
- og.png: **no source file in the repo** (no build script, no template, only the rendered `assets/og.png`). Text was read by looking at the image: "SURVIVES PRODUCTION" wordmark, headline "Websites & lead generation for small businesses.", chips "Websites, Hosting, Security, Automation, Maintenance". The `og:image:alt` in `index.html` says "websites and lead generation for small businesses".

## Option A: say the positioning line first

Home hero
- Headline: **Production support for AI agents and automations.**
- Second line: Built and proven on real contractor jobs.
- Subhead: I'm Noah. For five-plus years I've been the person who gets called when software breaks after it ships. I keep agents and automations running, and I prove it on real jobs.
- Button label (primary): **See it run on real jobs** (same link as today)

og.png text
- Headline: Production support for AI agents and automations.
- Chips: unchanged (Websites, Hosting, Security, Automation, Maintenance)
- Alt text to match: "Survives Production: production support for AI agents and automations"

/offer intro
Your tools only matter if they keep working. This is one of mine, running on real homes in the Quiet Corner. Pick a territory, see the numbers and the odds, and get 2 scored homes to drive by. One siding crew per territory.

/towns intro
This is what the job tools look at. We check the public record on every home in a town, then mail only the homes that look like real siding work. Counts only. No addresses, no names, nothing below the town.

/jobs intro
A live example of an automation I run in production. It ranks Quiet Corner homes that are due for exterior work. Drag a slider or flip a filter and the list re-sorts right here in your browser.

## Option B: lead with the problem, then the positioning line

Home hero
- Headline: **Your AI agent works in the demo. I keep it working in production.**
- Second line: Production support for AI agents and automations.
- Subhead: I'm Noah. My day job is production support, and I film the failures too. The contractor tools below are how I show it, on real jobs with real customers waiting.
- Button label (primary): **Watch the builds** (unchanged)

og.png text
- Headline: Your AI agent works in the demo. We keep it working in production.
- Chips: unchanged
- Alt text to match: "Survives Production: production support for AI agents and automations"

/offer intro
This offer runs on an automation I support myself. It scores homes from public records, mails the ones that look like siding work, and routes estimate requests to your crew. One siding crew per territory. The math and the odds are on the page.

/towns intro
Every town below was checked by the same automation, home by home. Only homes that look like real siding work get mailed, so the counts stay small and honest. Counts only. No addresses, no names.

/jobs intro
The job board is the front of an automation I keep running. It reads public records, scores each home, and ranks the ones due for exterior work. Change the weights and watch the ranking move.

## Fact check (every claim traced to the current site)

- "five-plus years" of production support, "gets called when software breaks after it ships", "film the failures": home page "Why the name".
- "real jobs", "real customers waiting": home page ("prove them on real jobs", "a real customer waiting").
- "2 scored homes", "one siding crew per territory", "the math and the odds are on the page": /offer meta description.
- "mail only homes that look like real siding work", "counts only": /towns.
- "reads public records, scores each home, ranks": home page and /towns.
- "routes estimate requests to your crew": home page (estimate forms that land in your inbox) and /offer.
- No new numbers, names, prices or guarantees in either option.
- Still **unverified, check first**:
  - "AI agents" are not described anywhere on the live site today, and nothing on it shows Noah supporting AI agents for a client. Both options claim the support service; the proof shown is contractor tools. Noah to confirm he wants to sell this.
  - Option A offer intro says "running on real homes". The site says trial numbers are posted as they come in; confirm the trial is live.
  - Option B calls the job tools "automations I support myself" and "keep running": confirm.
  - og.png: the new image has to be made by hand (no source in repo). Option B's "we" matches /towns, "I" matches the home page.
- The current page `<title>`, meta description and og:description still carry the old lead-generation wording. They are not rewritten here. Decision for Noah.

## Mocks

Static HTML, copied from the live pages with only the copy changed. Open `docs/copy-preview/option-a/index.html` or `option-b/index.html` from a local server at the repo root (assets load by relative path). Each has `/offer/`, `/towns/`, `/jobs/` beneath it.

- Not linked from any live page. The repo has no sitemap file. Each mock has `noindex,nofollow` and no canonical.
- Changes beyond text: asset and nav links made relative, canonical replaced by noindex.
- /offer mock keeps the live JS-filled lede; the new intro sits above it.
- /towns mock replaces the lede and drops the duplicate "Counts only" line (the new intro says it).
- /jobs mock has the embedded job data removed (it holds property records), so the board shows no rows. Only the intro is the point.
- Mock `<title>`, og tags and the og:image link are unchanged from the live pages.
