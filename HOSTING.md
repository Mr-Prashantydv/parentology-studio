# Parentology Studio · Single-owner hosting

This build targets **one Windows x64 host and one owner**. All projects are private to that account. Keep the editor behind HTTPS. Caddy is the public endpoint. Waitress listens on 127.0.0.1 port 17946. The desktop launcher uses a separate listener for local work and has no password gate. Never forward port 17945.

## Before opening access

- Use a dedicated, non-administrator Windows account. Keep the application in a local folder whose contents are readable and writable only by the service account and administrators. Keep the persistent data folder on a backed-up, access-controlled volume.
- Reserve a DNS name for the studio. Set its records to the host and allow inbound TCP 80 and 443 for Caddy. Leave both studio ports private. Review hosting, domain and transfer costs with the owner before provisioning.
- Use either the extracted Windows package, or the source installation below. The package includes the Python, Node and media runtimes, the built editor and Caddy. It does not include an account, password, AI login, episode, avatar, voice, media or API key. Install Chrome or Edge on the host for Remotion.
- Use one instance per data directory. Do not run the desktop editor on the same data concurrently. A restart clears in-memory job status. Check running tasks and provider receipts before stopping the service.

## Source installation

Use Python 3.12 x64, Node.js 22.12 or later, npm and Caddy 2. These commands run in PowerShell from the repository root. The virtual environment is named runtime so the same service commands work in either installation.

    py -3.12 -m venv runtime
    runtime\Scripts\python.exe -m pip install -r requirements.txt
    npm.cmd ci
    npm.cmd run build
    runtime\Scripts\python.exe -m unittest test_hosted test_studio

When using a source checkout replace runtime\python.exe in the following commands with runtime\Scripts\python.exe and use caddy.exe on PATH in place of gateway\caddy.exe.

## First launch

Open a private interactive terminal on the host. Choose a unique password with a password manager. The username is **owner**. Account creation and recovery are local commands. The application does not offer web registration or a default password.

    $env:STUDIO_DOMAIN = 'studio.example.com'
    runtime\python.exe hosted.py init
    runtime\python.exe hosted.py check
    gateway\caddy.exe validate --config Caddyfile
    runtime\python.exe hosted.py serve

Replace the example hostname with the chosen domain. Use the same environment setting and working directory in a second terminal.

    $env:STUDIO_DOMAIN = 'studio.example.com'
    gateway\caddy.exe run --config Caddyfile

For continuous service supervise the two foreground commands with separate Windows startup tasks or a service manager. Set the working directory to the installation root, use the dedicated user, supply STUDIO_DOMAIN to both tasks, and restart on failure. Keep Caddy’s certificate storage persistent. Do not log request bodies or cookies.

## Launch checks

1. Open the chosen domain over HTTPS in a private browser. Check that the certificate matches your domain. The root should show the owner sign-in screen. The public health endpoint /healthz should return only an OK status.
2. Before signing in, confirm /api/state and /media/V1.thumb.jpg return 401. After signing in, create a disposable script-only draft. Reload it, sign out, then confirm that the state endpoint returns 401 again.
3. Set up CLI sign-in on the host under the service account. The default is Codex CLI. Configure Claude CLI or the optional API modes only if wanted. Never transfer an existing workstation's login cache into a public repository. The Windows media provider vault is per user and machine. Media reconnection uses a local browser callback. It is unavailable through the hosted editor. Keep generation off until the service account, provider setup, presenter presets and costs are verified.
4. The core editor works without provider credentials. Keep API keys out of the browser and restrict the host environment. All model, generation and stock purchase actions remain subject to owner confirmation. Check media rights before publishing. The Shared Parenting research and storyboard test runs use private historical inputs and are separate from general editor jobs.

## Operations and recovery

The server stores the salted password hash, failed-login counter and revocable sessions in data/owner.sqlite3. Five failed attempts trigger a cooldown for the remainder of a five-minute window. Sessions end on logout, after one idle hour, after twelve total hours or on password rotation. From a trusted host terminal, run the following command to rotate the password and invalidate sessions.

    runtime\python.exe hosted.py rotate

Back up data, including projects, original files, exports, the account database and provider receipts, with the app stopped. Store backups encrypted and privately. For an upgrade, prepare a new folder and retain the old folder. Stop both services, transfer the private data directory, rerun the local checks, then switch services. Restore the previous folder if checks fail. Rotate the password after restoring an account database. Do not re-submit jobs with an unresolved charge.

Implementation references include [Flask security guidance](https://flask.palletsprojects.com/en/stable/web-security/), [Werkzeug password helpers](https://werkzeug.palletsprojects.com/en/stable/utils/#werkzeug.security.generate_password_hash), [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Waitress proxy settings](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html) and [Caddy HTTPS configuration](https://caddyserver.com/docs/automatic-https).

