# Parentology Studio

Turn a two-person script into a vertical video. Paste the conversation, check who says each line and choose how much help you want with research and editing. Preview the cut, leave a note on a specific moment and export a captioned MP4.

**v1.6.0** · Python + React · [Creative review](#creative-review) · [Video hooks](#video-hooks) · [Windows desktop](#start-locally) · [Private Linux server](deploy/README.md) · [Windows hosting](HOSTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)

## From script to reel

<p align="center">
  <a href="https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5"><img src="docs/demo/cover.jpg" width="231" alt="Watch the Parentology Studio walkthrough. How would you film three words?"></a>
</p>

<p align="center">
  <a href="https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5"><strong>Watch the demo</strong></a> · 30 seconds · 720p · <a href="docs/demo/Parentology-Studio.en.srt">English subtitles</a>
</p>

Watch a single note change the edit in *Shared Parenting*. At 00:17, the editor asks to cut to a hug while keeping the speaker’s voice. The revised shot plays at 00:21.

This earlier walkthrough uses saved agent results. Version 1.1.0 connects the three agents to the editor for new scripts and adds a new Create screen.

<details>
<summary>Play the video here on GitHub</summary>

https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5

</details>

## Start locally

Use Windows x64 with Python 3.12, Node.js 24, npm and Chrome or Edge. Run these commands in PowerShell.

```powershell
git clone https://github.com/Mr-Prashantydv/parentology-studio.git
Set-Location parentology-studio
py -3.12 -m venv runtime
.\runtime\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
.\runtime\Scripts\python.exe server.py --studio-port --open
```

Open [the local studio](http://127.0.0.1:17951/) if the browser does not open. The desktop app listens only on this computer. Keep its port private. Server installations use an owner password with a [private SSH tunnel](deploy/README.md) or [HTTPS](HOSTING.md).

### Video hooks

1. Paste your script in **Create** and choose **Video hook**. In an existing signature edit, open **B-roll → Video hook**.
2. Paste a public Instagram or Facebook reel link, use a direct HTTPS video URL, or upload an MP4, MOV or WebM. Choose a clip between 1 second and 3 minutes, up to 120 MB. Confirm you have permission to use it. For links, use footage without protected music. The importer uses no login cookies. If the site withholds the video, upload your own copy.
3. Select **Find best moment**. The local CLIP model scores frames against the dialogue and visual cues. It also checks exposure and motion. The best match is preselected, with up to two alternatives. Review the vertical crop, adjust the start and length (1–5 seconds), then choose **Use this moment**. The model matches pictures and does not transcribe speech.
4. The default plays the visual over the first line without changing the running time. For uploads with sound, you can instead play the excerpt with its audio before the script. Captions shift with the dialogue. The editor, MP4, SRT and shot list use the same timing. Replace or remove the hook without losing the underlying cuts.

**Hear the trim** — Click **Play selection** or a suggested moment. Release either slider to replay the adjusted section. **Sound on** mutes the preview when clicked. This control leaves the export settings unchanged.

Instagram links work with both /reel/ and /reels/ addresses. The importer matches the exact post and can preview its original speech with permission. It skips Instagram tracks marked as music, muted or restricted. If sound is missing, upload your own copy. Linked sound stays in the temporary preview. The saved visual plays under your narration.

The server removes the original file after conversion. Private matching previews expire after an hour. The selected clip remains in project media. Matching makes no paid model or generation calls. Normal hosting and bandwidth costs can still apply.

**Optional local setup** — Install [the matching dependencies](requirements-hook.txt) into the Python environment that runs Parentology. Put a compatible CLIP ViT-B/32 ONNX model in `runtime/vision/models/` with `tokenizer.json`, `text_model_quantized.onnx` and `vision_model_quantized.onnx`. Alternatively set `PARENTOLOGY_HOOK_VISION` to the parent of the models folder. The text and vision models must return matching projected embeddings for `input_ids` and `pixel_values`. Weights are separate from the repository. The studio never downloads them at runtime.

### First storyboard without accounts

1. Click **Try a sample** or paste the dialogue below. You can also import TXT, Markdown, SRT or VTT.
2. Click **Review lines** to check the speakers. **Auto hook** suggests a short opening quote from the script and keeps the spoken lines in order.
3. Click **Create storyboard**. Your work is saved locally. With a private portrait set installed, this action is under **Episode options**.
4. Select each line in the editor, choose **Create → Import MP4** and attach a recording with sound. Adjust framing, captions and timing. Use **B-roll** to import your own cutaways.
5. Choose **Export** and render a five-second test. Review the sound and text before exporting the full reel at 720p or 1080p.

```text
Vimal: Bachcha ro raha hai. ‘Chup ho jao’ ki jagah kya bolun?

Navnidhi: Kaho, ‘Main yahin hoon. Ek hug chahiye, ya bas paas baithun?’
```

**What comes with the repository?** You get the editor, planning logic, renderers, sign-in service and tests. A clean checkout uses your own recordings. The presenters’ original photos, voice IDs, licensed footage, saved episodes, account settings and login sessions stay private. You can create a storyboard, edit imported footage and export a video without a model subscription.

## How the automatic workflow works

Paste the script, select a format in **Create** and click **Create reel**.

- **Avatars** shows the hosts on camera. Choose a matching pair from Daylight, Midnight, School mornings, After bedtime, Ask Parentology, Weekend parenting or Podcast studio. The app verifies both private portraits before offering a pair.
- **Voice only** makes a narrated vertical video. The app uses matching saved HeyGen speech first, including audio extracted from a verified presenter take. For a new line, review the wording and approve a speech recording. The request sends text and voice settings to HeyGen. It skips portrait uploads and avatar generation.

Voice only appears when the private host voices are configured. For a new recording the host also needs its HeyGen subscription sign-in and account check. The editor matches footage and stills to the narration, then fills the remaining time with animated illustrations drawn locally. Preview and export share the same illustrations. They can cover an entire episode when no footage fits. The timeline and CSV name illustrated actions. General illustrations appear as **Motion graphics**.

The Creative agent uses the script and word timings to plan each shot. A short exclamation can trigger a closer crop of the same vertical clip. If the audio has no timestamps, the editor estimates them from the script. A matching verified clip can establish a subject even when it does not show the exact reaction. Check the action and crop before publishing.

For example, try “Apple or banana? Then rinse them together.” The editor can illustrate both foods and switch to the tap on the next phrase. This works with common English, Hindi and Hinglish terms for carrots, peas, tomatoes, cucumbers, apples, oranges, broccoli, bananas and potatoes. Other subjects still use available footage or the general illustration set. Drop a photo or cutaway over any illustrated section to replace it for that interval. These drawings require no image or video generation service.

| Stage | What happens | What you can review |
| --- | --- | --- |
| Director | Identifies speakers and directions, preserves the dialogue and plans the episode | Script, speakers and opening |
| Research | Flags claims, suggests hooks and matches cutaways to the saved library. Live research can check web sources and suggest news visuals | Sources, warnings and shot ideas |
| Recordings | Reuses matching takes or pauses for a new recording. Voice only requests speech, Avatars requests speech and video | Speaker, wording, format and expected length |
| Creative Director | Plans the opening, speaker reactions, visual explanations and payoff against the recording | Storyboard and editable timeline |
| Creative Reviewer | Checks the plan and the assembled cuts locally, flags long holds and clears distracting overlaps | Timecoded notes under Review |
| Editor | Renders locally with FFmpeg and a canvas overlay or Remotion, mixes audio and checks the exported reel | Vertical MP4, SRT subtitles and CSV shot list for the new workflow |

Check claims and image rights before publishing. A source link does not grant permission to reuse news photos. The studio can search Wikimedia Commons for public-domain and CC0 files. Magnific search and stock licensing are separate approval steps.

### Creative review

New automatic edits can insert short [HyperFrames](https://github.com/heygen-com/hyperframes) animations. A spoken comparison can bring the two choices on screen in sequence. The editor can also illustrate an overload list, show the simplest route through a decision, return to a previously introduced pair of shirts or emphasize a short phrase from the script. These are specific templates. Other passages keep the usual presenter, available footage or narration art.

The local worker uses the pinned HyperFrames runtime, GSAP, a fresh offline browser context and FFmpeg. It accepts word positions and text from the script. It never runs code supplied by a model. It caches silent clips in private project media so preview and export play the same pictures. If the browser or renderer is unavailable, the editor keeps the standard cut and adds a warning. No additional model, stock or video service is called for these animations.

Choose **Review → Creative review** in the editor. Click a time to inspect a decision. The report describes the automatic cut at export. The reviewer checks selected openings, short fragments, competing graphics and a small set of possible conflicts between spoken words and footage titles. A hold over 12 seconds prompts a check for a suitable visual. The reviewer can leave the speaker on screen when there is no fit. It preserves research warnings. Verify the actual footage, claims and rights before posting. Use **Insights** for measured audience results.

### Choose how the agents run

Open **Settings**. **Check connections** reads sign-in status without sending your script. Use the official Codex or Claude Code command-line program on the computer running the studio. Sign in under the same operating system account that runs Parentology. Codex is the default. The app accepts ChatGPT sign-in for Codex and Claude.ai sign-in for Claude Code.

| Planning option | Live model work |
| --- | --- |
| Local planning and saved sources | No model sessions. Turn off stock search and use existing recordings for an offline run |
| Automatic edit with web research | Local Director and Creative with one approved web Research request |
| Live Director, Research and Creative | Separate approval for each agent. Research is the web step |

**Spending controls.** Subscription requests use your plan allowance and may incur extra charges if enabled on your account. The studio has no OpenAI or Anthropic API-key mode. It never automatically switches to another model or generates a fallback image. If an agent fails, review the error, choose local planning or explicitly switch and approve a different session. HeyGen and Magnific have their own accounts and costs. Keep provider credentials out of the repository.

**Choose a model.** Under **Settings**, choose a planning option with live research, then a provider and model. The browser remembers one choice per provider. **Provider default** follows the provider's default. You can also enter a custom ID. The editor uses the same picker under **Models**.

The menu reads the local Codex or Claude Code model list on the machine running Parentology. **Refresh** rereads that list without starting a model session. When the list is unavailable, the menu labels its built-in choices as saved choices. Plan access can change. Choosing a model does not test access or authorize spending.

### Manage saved videos

Open **Projects → Manage videos** or **Settings → Manage videos** to see finished exports and their sizes. In the editor, **Export** lists just the current project's videos. Preview or download a copy before deleting.

**Delete → Delete permanently** removes one exported MP4, its subtitles and shot list, and any insights for that export. The project, original recordings, library footage, other cuts and provider receipts stay in place. Active projects stay protected until the job finishes or is cancelled. The size shown covers the export files on the computer running Parentology. Copies you downloaded elsewhere are unaffected.

### Review and compare

- Pause the preview and leave an edit note for the selected line. Review model-assisted changes before applying them.
- **Insights → Compare openings** can make two versions from suitable saved takes and cutaways. The opening picture changes while sound and captions stay matched.
- Enter reach, watch time, skip rate, saves and shares at 24 hours, 72 hours or seven days. The studio uses manually entered results. It does not publish posts or pull social analytics.
- Back up the private `data` folder, including projects, media, exports and receipts. Check provider history before retrying an interrupted paid job.

## Protect the studio

The desktop app trusts programs on your computer. Keep it on loopback. Use the hosted owner sign-in for remote access. Open **Settings → Check browser sessions** to see how many other sessions are active. You can end them without stopping an export. Read the [security guide](SECURITY.md) for backup, account recovery, release checks and private reporting.

## Run the checks

Run these from the repository root after the build. The browser check uses temporary test media and blocks provider calls.

```powershell
.\runtime\Scripts\python.exe -m unittest discover -p "test_*.py"
node.exe --test (Get-ChildItem src/signature -Filter '*.test.mjs').FullName
.\runtime\Scripts\python.exe check_composer.py
.\runtime\Scripts\python.exe -I check_release.py
```

The historical agent experiments under the lab folders use separate fixtures. Their original private inputs are excluded. Tests that require those recordings and receipts are skipped on a clean checkout.

## Code map

| Path | Responsibility |
| --- | --- |
| [src/Composer.jsx](src/Composer.jsx), [script_brief.py](script_brief.py) | Script input, speaker review, hook and look selection |
| [production.py](production.py), [models.py](models.py) | Agent handoffs, sign-in checks, approvals and recovery |
| [Director](director_lab/studio.py), [Research](research_lab/studio.py), [Creative](creative_lab/studio.py) | Planning, evidence and editing decisions |
| [Audience planning](creative_lab/audience.py), [Creative Reviewer](creative_lab/reviewer.py), [HyperFrames](creative_lab/render_cards.mjs) | Word cues, local review and motion graphics |
| [providers.py](providers.py), [studio_looks.py](studio_looks.py) | Media accounts, portrait verification and take reuse |
| [src/signature](src/signature), [mixdown.py](mixdown.py), [reel_checks.py](reel_checks.py) | Captions, motion, sound and output checks |
| [hosted.py](hosted.py), [owner_auth.py](owner_auth.py), [Caddyfile](Caddyfile) | Private owner sign-in and HTTPS |

This is a single-owner workspace. Keep the service private and sign in to your providers on the machine running the app.
