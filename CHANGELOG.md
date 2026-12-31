# Parentology Studio changes

## 1.6.0

- Plan the opening, reactions and payoff around the recorded dialogue. Live Creative can select an exact spoken phrase by word number within its existing approval.
- Animate comparisons, quotations and visual metaphors with the local HyperFrames runtime. Reuse silent inserts in the editor and final MP4.
- Show local Creative Reviewer notes with clickable times in **Review**. Preserve selected video hooks, remove distracting planned fragments and keep factual warnings visible.
- Keep the existing presenter and narration renderers as fallbacks. No new paid service is required.

## 1.5.2

- Hear available original speech while trimming a video hook. Play a suggestion or release the Start or Length slider to hear the adjusted selection. Pause or mute the preview independently of final audio.
- Keep linked audio in temporary preview storage only. Skip Instagram music and muted or restricted tracks. If sound is unavailable, keep the silent preview and offer an upload.

## 1.5.1

- Fix imports for public Instagram Reels that list separate video and audio tracks. Select the requested post by ID, prefer its highest available video resolution, and skip audio, protected streams and unrelated suggestions.

## 1.5.0

- Add **Video hook** to Create and the B-roll editor. Import permissioned public reel links, direct video URLs or uploads.
- Match shots to a script with local visual AI. Preview up to three moments, adjust the trim and keep the original edit available.
- Play a silent cutaway over narration or start with an uploaded clip and its audio. Keep preview, export, captions and shot list synchronized.
- Protect previews with the existing owner session. Restrict link imports to public HTTPS destinations and expire temporary previews after one hour.

## 1.4.0

- Choose a model for each subscription in Settings or the editor. The list uses local CLI catalogs and identifies saved choices when a catalog is missing. A backup model still needs approval.
- Manage exports from Settings, Projects or the editor. Preview, download or permanently remove one cut and see the space freed. Active projects are protected.
- Keep completed manual renders in the project even when the browser closes. Prevent stale saves and undo history from restoring links to deleted videos.

## 1.3.1

- The owner can check and sign out other browser sessions from Settings. Current work and provider connections stay in place.
- The desktop app applies same-origin browser controls and private cache headers to recordings and downloads. The temporary renderer keeps its separate per-job media access.
- Hosted startup now checks signed-out access to voice recordings, exports, captions, shot lists and the session count.
- Added a security guide, private file exclusions and a GitHub check for tracked release paths. The npm package is marked private to prevent accidental publication.

## 1.3.0

- Match narration to the subject in the opening line and cut closer on a short spoken reaction. The footage continues from the same frame.
- Give Creative the recorded word timings. The editor can draw a choice between two foods and carry those foods into a rinsing scene at the next action.
- Identify these illustrations in the timeline and CSV. Manual footage or photos can cover part of a scene without removing the rest.

## 1.2.0

- Choose **Voice only** or **Avatars** on the Create screen. Preserve the script when switching and the format when making a new cut.
- Reuse exact-match HeyGen audio or approve speech one line at a time. An interrupted speech request stays blocked against duplicate charges.
- Edit narration with footage and photos. Locally drawn scenes fill every remaining frame in the preview and export. The shot list identifies these intervals.

## 1.1.1

- Run the editor on a private Ubuntu server. The [Linux guide](deploy/README.md) covers owner sign-in, SSH access, startup and fresh provider sign-in.
- Keep the public HTTPS configuration separate from a single loopback address for private access. Both paths require owner authentication.
- Use Linux FFmpeg, FFprobe and headless Chrome. Remotion now reads the studio modules correctly and chooses a worker count within the available CPU limit.
- Encrypt optional Linux media sessions using a separate host key. Windows continues to use the current user's protected storage.

## 1.1.0

- Create a storyboard from pasted text, Markdown or subtitles. Check speaker detection and choose an opening line before starting a reel.
- Import personal recordings on a fresh install. Private installations can choose from seven verified portrait pairs and reuse matching takes.
- Run Director, Research and Creative through the editor with saved progress and a separate decision for each external step.
- Use only Codex and Claude Code for live planning. The app rejects legacy paid model routes and image-generation jobs. Account usage limits still apply.
- Review captions, audio and B-roll, compare two openings and enter audience results in Insights. The editor exports MP4, SRT and CSV.
- Check the owner login, installed studio pairs and provider sign-ins on Windows. See the [hosting guide](HOSTING.md).

### Upgrading from 1.0

Back up the private data folder first. Finish pending jobs or stop them after checking provider history. Retired API approvals cannot be reused. Reinstall the locked dependencies, rebuild the editor and restart the server. Existing saved episodes remain local. Sign in to the official tools on the machine running the app.

## 1.0.0

Initial public editor with script and timeline editing, saved agent experiments, single-owner sign-in and a [30-second video walkthrough](https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5).
