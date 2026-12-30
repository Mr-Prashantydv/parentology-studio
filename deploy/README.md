# Private Ubuntu hosting

This setup runs one editor for one owner. It uses a dedicated Linux account and an encrypted SSH connection. The app has no public web listener. The host needs persistent disk space for video files. Check running costs and any limits on credits before provisioning a server.

## Prepare a clean host

Tested with Ubuntu 24.04 x64, Python 3.12 with venv, Node.js 24, FFmpeg, FFprobe, systemd and Chrome Headless Shell. Keep the SSH host key verified. A cloud identity proxy can carry the SSH connection.

1. Create a system user and group named `parentology`, with home `/var/lib/parentology` and no login shell. Only that account and administrators should be able to read the home directory. Create its private `data` directory with mode 0700.
2. Place a clean source checkout in `/opt/parentology/app`. Install Node under `/opt/parentology/node` or adjust the PATH in both files in this directory. Use a fresh checkout without a data folder. If upgrading, stop the service after current exports finish and preserve the existing data and key.
3. Build with a non-root account. The following commands assume write access to the installation directory during this step. Use matching Linux packages. Install the shared libraries needed by Chrome before launch.

```sh
cd /opt/parentology/app
export PATH="/opt/parentology/node/bin:$PATH"
python3 -m venv ../venv
../venv/bin/pip install -r requirements-linux.txt
npm ci --ignore-scripts --no-audit --no-fund
npm run build
export PLAYWRIGHT_BROWSERS_PATH=/opt/parentology/browsers
node node_modules/playwright-core/cli.js install --only-shell chromium
shell_path=$(find "$PLAYWRIGHT_BROWSERS_PATH" -type f -name chrome-headless-shell -print -quit)
test -x "$shell_path" && ln -s "$shell_path" "$PLAYWRIGHT_BROWSERS_PATH/shell"
test ! -e data && ln -s /var/lib/parentology/data data
```

Make the code, runtimes and browser read-only to the service user. The data link must point to the private directory. Keep account settings, portrait files, recordings, exports, sign-in sessions and the database out of Git. A fresh install can work with imported recordings.

## Set up owner access

Install the supplied service and owner command as an administrator. The following key creation step is for first installation only. It creates a separate local key for encrypted media sign-ins and refuses to overwrite an existing key.

```sh
cd /opt/parentology/app
sudo install -d -m 0750 -o root -g parentology /etc/parentology
sudo /opt/parentology/venv/bin/python - <<'PY'
from cryptography.fernet import Fernet
import grp, os
os.umask(0o077)
with open('/etc/parentology/media.key', 'xb') as f:
    os.fchown(f.fileno(), 0, grp.getgrnam('parentology').gr_gid)
    os.fchmod(f.fileno(), 0o640)
    f.write(Fernet.generate_key())
PY
sudo install -m 0755 deploy/parentology-owner /usr/local/bin/
sudo install -m 0644 deploy/parentology.service /etc/systemd/system/
sudo -H -u parentology /usr/local/bin/parentology-owner init
sudo -H -u parentology /usr/local/bin/parentology-owner check
sudo systemctl daemon-reload
sudo systemctl enable --now parentology.service
```

From your own computer, replace `studio-host` with your verified SSH host. Keep this connection open while using the editor.

```sh
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L 127.0.0.1:17952:127.0.0.1:17946 studio-host
```

Open [the private studio](http://parentology.localhost:17952/) in Chrome or Edge and sign in as **owner**. The browser connects to a dedicated loopback name on your computer. SSH encrypts the connection between machines. The server accepts this specific browser address only in tunnel mode and retains secure cookies and origin checks. Never forward a public port to either loopback endpoint. Signing out revokes your session. Closing the tunnel leaves the server running.

## Optional HTTPS address

The service starts in private tunnel mode. To add a public owner sign-in page, point an unused hostname at the server. Use a dedicated HTTPS reverse proxy with an exact hostname match. The repository's Caddyfile uses `STUDIO_DOMAIN` and forwards to loopback. Permit only web traffic on TCP 80 and 443 in addition to your existing administrative access. Keep the studio and media callback ports private.

Set `STUDIO_DOMAIN` to the same hostname without a scheme or port in the proxy and the Parentology service. Set `STUDIO_KEEP_TUNNEL=1` in the Parentology service to keep the existing SSH shortcut working as well. This option is off by default. The two addresses share the editor and owner account, with separate sign-in cookies and origin checks. Route only the HTTPS hostname through the proxy. Never route the tunnel hostname through it.

Check the proxy configuration before starting it. Once DNS and HTTPS work, confirm HTTP redirects to HTTPS, signed-out visitors land on the owner sign-in page, and private endpoints including `/api/state` and `/api/exports` return 401. Test the SSH shortcut separately if enabled.

## Optional providers

Install the official subscription clients under `/opt/parentology/cli` with npm using that directory as the prefix. Confirm the native executables work. Keep the service environment free of API keys. On the server, run `sudo -H -u parentology /usr/local/bin/parentology-owner` followed by one of the following options.

| Option | Result |
| --- | --- |
| `connections` | Checks saved sign-ins and studio files without starting a job |
| `codex` | Opens the ChatGPT device sign-in flow |
| `claude` | Selects the Claude.ai subscription sign-in flow |
| `rotate` | Changes the owner password and revokes existing browser sessions |

For HeyGen or Magnific, supply the matching public OAuth registration in the private data folder. Start a separate SSH connection from your computer for each sign-in. The registered callback is `http://127.0.0.1/callback`. Port 80 must be available on the computer running the browser.

```sh
ssh -tt -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L 127.0.0.1:80:127.0.0.1:17948 studio-host sudo -n -H -u parentology /usr/local/bin/parentology-owner connect-heygen
```

For Magnific, use `connect-magnific` instead. Complete the provider's sign-in on that computer. Keep the private URL and codes to yourself. The command ends after the browser callback or timeout. Avoid moving login caches between devices. Live planning, footage and presenter generation require separate approval.

## Verify and maintain

Use `systemctl is-active parentology` to check the service. Confirm signed-out requests to `/api/state` return 401. Import a recording, export a five-second preview and verify audio and video. Check disk space regularly. Keep protected copies of your project data and store key material separately if you require recovery. Review the status of pending provider jobs before restarting the service. The CPU and memory limits in the service file suit a four-core server with 16 GB of RAM. Adjust them for smaller hosts.
