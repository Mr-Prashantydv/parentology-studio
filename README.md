# Parentology Studio

A single-owner web app for making vertical conversations from a script. The Python service manages projects, media and jobs. The React editor uses Remotion for preview and export.

## From script to reel

<p align="center">
  <a href="https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5"><img src="docs/demo/cover.jpg" width="231" alt="Watch the Parentology Studio walkthrough. How would you film three words?"></a>
</p>

<p align="center">
  <a href="https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5"><strong>Watch the demo</strong></a> · 30 seconds · 720p · <a href="docs/demo/Parentology-Studio.en.srt">English subtitles</a>
</p>

Watch a single note change the edit in *Shared Parenting*. At 00:17, the editor asks to cut to a hug while keeping the speaker’s voice. The revised shot plays at 00:21.

The walkthrough combines saved Director, Research and Creative results with a manual edit in the app. The automated workflow for new scripts is still in development.

<details>
<summary>Play the video here on GitHub</summary>

https://github.com/user-attachments/assets/275d36c0-b0fd-4072-9745-33594e4ec9f5

</details>

## Get started on Windows x64

Use Python 3.12, Node.js 22.12 or newer, npm and Chrome or Edge. In PowerShell from the project root run

    py -3.12 -m venv runtime
    runtime\Scripts\python.exe -m pip install -r requirements.txt
    npm.cmd ci
    npm.cmd run build
    runtime\Scripts\python.exe -m unittest test_studio test_hosted

For a private hosted installation follow [the owner setup and HTTPS guide](HOSTING.md). Create the password in the host terminal. A fresh checkout contains no owner account, default password, sample recordings or provider logins. Keep the data directory private.

For workstation use, start the loopback-only desktop editor with the following command.

    runtime\Scripts\python.exe server.py --open

Do not proxy or share the desktop port. It is a local editing service without authentication.

## Editing a reel

Choose **New episode** and enter one turn per line. A short example follows.

    Vimal: What should we do with our free afternoon?
    Navnidhi: Pick a book together and read the first page.

Create a storyboard, import matching speaker takes, then review the timeline. Optional actions can research the script, source cutaways and propose changes. Confirm the provider and potential cost before each external action. The export dialog starts with a short local preview. Check source permissions before publishing.

The editor supports signed-in Codex and Claude CLI sessions. OpenAI and Anthropic API modes are separate options. The server account must have its own authorized credentials. HeyGen and Magnific integrations need compatible local setup. Keep provider credentials, client registrations, speaker presets and recordings outside version control.

## Code map

| Directory or file | Purpose |
| --- | --- |
| `server.py`, `media.py`, `src/` | Local editor, timeline, media handling and export |
| `hosted.py`, `owner_auth.py`, `Caddyfile` | Private hosted service with password access and HTTPS proxy |
| `director_lab/` | Script intake, agent handoffs and final validation |
| `research_lab/` | Evidence checks, visual search and footage matching |
| `creative_lab/` | Storyboard, pacing, captions, motion and visual revisions |

The agent labs include a specific evaluation workflow for Shared Parenting. Replaying those experiments requires the original private project, model receipts, research catalogues, optional vision tools and media. The public repository excludes those inputs. The core editor and service tests can run without them. Lab scripts for live provider tests are separate from the editor and require approval.

Use the project as a private single-owner workspace. The sign-in service does not implement team access or public registration.
