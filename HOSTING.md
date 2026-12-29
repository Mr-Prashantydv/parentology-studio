# Parentology Studio · Windows hosting

For Ubuntu, use the [private Linux deployment guide](deploy/README.md).

This build targets **one Windows x64 host and one owner**. All projects are private to that account. Keep the editor behind HTTPS. Caddy is the public endpoint. Waitress listens on 127.0.0.1 port 17946. The desktop launcher uses a separate listener for local work and has no password gate. Keep ports 17945, 17946, 17947 and 17951 off the public internet. Never proxy the desktop launcher.

## Windows server sizing

Use this for the owner's personal Windows VPS. Start with 4 vCPUs, 8–16 GB RAM and 100 GB or more of SSD space for one editor. This is a sizing estimate. Allow more storage for high-resolution recordings, archived stock, exports and encrypted backups. Test with a short local cut before committing to a larger server.

## Before opening access

- Use a dedicated, non-administrator Windows account. Keep the application in a local folder whose contents are readable and writable only by the service account and administrators. Keep the persistent data folder on a backed-up, access-controlled volume.
- Reserve a DNS name for the studio. Set its records to the host and allow inbound TCP 80 and 443 for Caddy. Leave both studio ports private. Review hosting, domain and transfer costs with the owner before provisioning.
- Use either the extracted Windows package, or the source installation below. The package includes the Python, Node and media runtimes, the built editor and Caddy. It does not include an account, password, AI login, episode, avatar, voice, media or API key. Install Chrome or Edge on the host for Remotion.
- Use one instance per data directory. Do not run the desktop editor on the same data concurrently. A restart clears in-memory job status. Check running tasks and provider receipts before stopping the service.

## Optional local media tools

The application archive ships empty. It excludes speech and vision models, library media, accounts and prior episodes. **Make reel** can use imported recordings. The optional local speech directory is runtime/speech, or set PARENTOLOGY_SPEECH_HOME for the service. Supply kokoro-v1.0.onnx and voices-v1.0.bin there, and install kokoro-onnx 0.7.0 with its dependencies in the lib subdirectory for the matching Windows Python version. Use only model files licensed for your use. Local voices are generic. Restart the service after configuration.

Optional image matching uses runtime/vision with NumPy, Pillow, ONNX Runtime and tokenizers, plus compatible CLIP tokenizer.json, text_model_quantized.onnx and vision_model_quantized.onnx files inside runtime/vision/models. The fallback uses library titles. Neither path automatically downloads models. Keep the production service on a single process per data directory. The application stores approvals and drafts under data/production. Back up that directory alongside the project files. A restart marks interrupted productions for review.

## Source installation

Use Python 3.12 x64, Node.js 22.12 or later, npm and Caddy 2. These commands run in PowerShell from the repository root. The virtual environment is named runtime so the same service commands work in either installation.

    py -3.12 -m venv runtime
    runtime\Scripts\python.exe -m pip install -r requirements.txt
    npm.cmd ci
    npm.cmd run build
    runtime\Scripts\python.exe -m unittest test_hosted test_studio

When using a source checkout replace runtime\python.exe in the following commands with runtime\Scripts\python.exe and use caddy.exe on PATH in place of gateway\caddy.exe.

## Install the app and optional private files

Extract the Windows x64 application archive to a short path such as C:\Studio. Work from this folder. For a source install, use the substitutions above. The **Create storyboard** option works with your own recordings on a clean installation.

The optional owner-only archive is separate. Extract it into the same folder for a fresh installation, checking that the paths start with data/media. It contains the 14 approved portraits, previews, presenter and voice settings, the expected HeyGen account name and public client registration fields for browser sign-in. Treat the entire archive as private. It contains no authorized sessions. Do not overwrite an existing data directory. Install previously licensed stock or projects separately if required.

## Set up the owner and tools

Use an interactive terminal on the VPS, signed in as the dedicated service user. Set a unique owner password using a password manager. The username is **owner**. Account creation and recovery happen on the host. There is no default password or registration page.

    $env:STUDIO_DOMAIN = 'studio.example.com'
    runtime\python.exe hosted.py init
    runtime\python.exe hosted.py check
    gateway\caddy.exe validate --config Caddyfile

Install Codex and Claude Code separately for this Windows user if you want live agents. Use their original command-line programs and their own interactive sign-in flows. Use your personal ChatGPT login with Codex and your own Claude subscription with Claude Code. The studio does not collect their credentials. Keep API keys out of the server environment and leave any paid extra usage off if you want a hard spending boundary. Avoid attaching other accounts or unrelated tools to this user. Only the owner may use these sessions. Do not share this sign-in or offer access to other customers.

    codex login
    claude auth login
    runtime\python.exe hosted.py connections

The connections command checks the login types and local media setup. It never sends a script or starts generation. Missing sign-in, a failed agent or an unsupported login stops that step. Switches, new provider requests, and new presenter takes require their own approval. Check the provider billing dashboard after an interrupted operation.

For HeyGen and Magnific, use the owner's compatible public browser registrations in data/media-clients.json. Run each optional command in the service user's interactive desktop on the VPS. Stop Caddy temporarily because the browser callback uses 127.0.0.1 on port 80. Never copy the workstation vault, browser cookies or CLI login caches. Reconnect on the VPS using the provider's own sign-in page. The hosted website deliberately cannot do this.

    runtime\python.exe hosted.py connect-heygen
    runtime\python.exe hosted.py connect-magnific
    runtime\python.exe hosted.py connections

## Start the private site

Use your actual DNS name instead of studio.example.com. Start the application after the checks succeed.

    $env:STUDIO_DOMAIN = 'studio.example.com'
    runtime\python.exe hosted.py serve

Use the same folder in a second terminal.

    $env:STUDIO_DOMAIN = 'studio.example.com'
    gateway\caddy.exe run --config Caddyfile

For continuous service supervise the two foreground commands with separate Windows startup tasks or a service manager. Run at machine startup even if the owner is logged off. Set the working directory to the installation root, use the dedicated account with its profile loaded, supply STUDIO_DOMAIN to both tasks, prevent duplicate instances and restart on failure. Keep Caddy certificate storage persistent. Do not log request bodies or cookies. Restrict remote administration to trusted networks. Test an unattended reboot and repeat the sign-in checks.

## Launch checks

1. Open the chosen domain over HTTPS in a private browser. Check that the certificate matches your domain. The root should show the owner sign-in screen. The public health endpoint /healthz should return only an OK status.
2. Before signing in, confirm /api/state and /media/V1.thumb.jpg return 401. After signing in, create a disposable script-only draft. Reload it, sign out, then confirm that the state endpoint returns 401 again.
3. In Settings choose Check connections. Verify the two sign-in types. No provider action should run while you inspect this screen.
4. Create a second local draft, import your own recordings, export a five-second preview and verify its picture and sound. Before approving a real job, verify portraits, provider account, extra usage limits and stock rights. Tests in the public repository use simulated provider responses.
5. Check backup recovery, available disk, provider receipt storage, Windows update scheduling and startup after a reboot. Keep the old installation until the replacement passes these checks.

## Operations and recovery

The server stores the salted password hash, failed-login counter and revocable sessions in data/owner.sqlite3. Five failed attempts trigger a cooldown for the remainder of a five-minute window. Sessions end on logout, after one idle hour, after twelve total hours or on password rotation. From a trusted host terminal, run the following command to rotate the password and invalidate sessions.

    runtime\python.exe hosted.py rotate

Back up data, including projects, original files, exports, the account database and provider receipts, with the app stopped. Store backups encrypted and privately. For an upgrade, prepare a new folder and retain the old folder. Stop both services, transfer the private data directory, rerun the local checks, then switch services. Restore the previous folder if checks fail. Rotate the password after restoring an account database. Do not re-submit jobs with an unresolved charge.

Implementation references include [Flask security guidance](https://flask.palletsprojects.com/en/stable/web-security/), [Werkzeug password helpers](https://werkzeug.palletsprojects.com/en/stable/utils/#werkzeug.security.generate_password_hash), [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Waitress proxy settings](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html) and [Caddy HTTPS configuration](https://caddyserver.com/docs/automatic-https).


See [Claude Code usage and account rules](https://code.claude.com/docs/en/legal-and-compliance) and [Windows credential protection](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).
