# Social asset upload checklist (for Noah)

Nothing here is posted or logged in by Claude. Files are in `brand-rollout/out/` (rebuild: `node brand-rollout/build.js`).
Look: navy `--ink` background, SP mark from `assets/logo.svg`, Inter, tagline "Websites and lead generation for small businesses" (edit `TAG` in `build.js` if you want different).

**Sizes are NOT verified.** The platform help pages are not reachable from the build VM, so every size below is from memory and marked *unverified, check first*. Open the cited help page before uploading; if a size changed, edit `brand-rollout/specs.json` and rebuild.
Menu paths are also unverified, check first: platforms rename them often.

| Platform | Asset | File | Size (px) | Cite (unverified, check first) |
|---|---|---|---|---|
| YouTube | Banner | `youtube-banner.png` | 2048x1152 (safe area 1235x338, centered) | support.google.com/youtube, "Channel art" |
| YouTube | Avatar | `youtube-avatar.png` | 800x800 (shown as circle) | support.google.com/youtube, "Channel icon" |
| X | Header | `x-header.png` | 1500x500 (avatar covers bottom-left) | help.x.com, profile header photo |
| X | Avatar | `x-avatar.png` | 400x400 (circle) | help.x.com, profile photo |
| LinkedIn | Company banner | `linkedin-banner.png` | 1128x191 | linkedin.com/help, Company Page cover |
| LinkedIn | Company logo | `linkedin-logo.png` | 300x300 | linkedin.com/help, Company Page logo |
| Facebook | Page cover | `facebook-cover.png` | 1640x624 (2x of 820x312) | facebook.com/help, Page cover photo |
| Facebook | Page profile | `facebook-profile.png` | 720x720 (circle on desktop) | facebook.com/help, Page profile picture |

Personal LinkedIn profile banner is a different size (1584x396, unverified, check first); not built. See decisions.

## YouTube (YouTube Studio)
1. studio.youtube.com, then **Customization**, then **Profile** tab.
2. **Banner image**: Change, pick `youtube-banner.png`, crop box should hold the text, Done, **Publish**.
3. **Picture**: Change, pick `youtube-avatar.png`, Done, **Publish**.

## X
1. Profile, **Edit profile**.
2. Click the header camera icon, pick `x-header.png`, Apply.
3. Click the avatar camera icon, pick `x-avatar.png`, Apply, **Save**.

## LinkedIn (Company Page, admin view)
1. Your Page, **Edit page** (pencil).
2. Logo: upload `linkedin-logo.png`. Cover image: upload `linkedin-banner.png`.
3. **Save**.

## Facebook (Page)
1. Switch into the Page profile, open the Page.
2. Camera on the cover: **Upload photo**, `facebook-cover.png`, drag to fit, **Save changes**.
3. Camera on the profile picture: **Upload photo**, `facebook-profile.png`, **Save**.

## After upload
Check on desktop and phone that no text is cut off; note any size that platform rejected so `specs.json` gets corrected.
