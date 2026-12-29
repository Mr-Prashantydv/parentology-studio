# Security and privacy

Parentology is a single-owner video editor. The source is public. Each installation has its own private projects, recordings and provider connections.

## Report a concern privately

Use [GitHub private reporting](https://github.com/Mr-Prashantydv/parentology-studio/security/advisories/new). Include the version, operating system, whether you used the desktop or hosted app, and the outcome you expected. Use a disposable example. Leave out recordings, session links, passwords, cookies, account identifiers and provider credentials. Avoid posting private details in issues or pull requests.

Use the latest tagged release. This project does not maintain separate security branches for older versions.

## Choose an access boundary

- **Desktop** runs on loopback without a password. Use it only on a trusted computer and operating system account. Other local programs can access it. Keep it off shared networks and never point a public proxy at it.
- **Hosted** requires the owner password. Use a private SSH tunnel with identity checks, or a correctly configured HTTPS proxy. The app itself does not provide multi-factor authentication. Enable it on the account controlling access to the host. See [Linux hosting](deploy/README.md) and [Windows hosting](HOSTING.md).
- **Sessions** expire after an hour of inactivity or twelve hours from sign-in. In Create, open **Settings → Check browser sessions**. If other sessions are active, **Sign out other sessions** ends them and keeps the current browser connected. In-progress jobs continue, and signing out cannot remove copies already downloaded.

## Keep accounts and media private

Use a unique owner password. Keep the service account separate from administrator accounts. Keep the app, rendering tools and operating system updated. Sign into provider tools as the service user and restrict read access to its home folder.

HeyGen and Magnific credentials use Windows user protection or a separate Linux encryption key. Protect that key separately from the project archive. Project files, scripts and exports rely on host file permissions and storage protection. Maintain an encrypted backup and rehearse a restore in isolation. Never put the deployment folder, credentials or private backups in Git.

For a private run, choose local planning, disable stock searches and use saved recordings. Check the operation and provider on each approval prompt. See [the workflow guide](README.md#how-the-automatic-workflow-works) for the planning choices.

## Before publishing changes

Run the following commands from the checkout after staging. Review the file list and contents before every push.

~~~
git diff --cached --stat
git diff --cached --check
python -I check_release.py
~~~

The release check flags ignored files that made it into the Git index, special entries such as symlinks and missing example exclusions. It only checks paths and file types. It cannot detect a credential pasted inside an ordinary source file. GitHub runs the same check on pull requests and pushes to main. Once pushed, the contents of a public commit may already have been copied.

## If access is lost or a credential is exposed

From a trusted device, restrict access to the host. Rotate the owner password from the host console to invalidate all existing sessions. Revoke affected provider sessions at the provider, check usage and sign back in. If a secret reached Git, revoke it first, then arrange repository cleanup. If the host itself may be compromised, use a clean environment for recovery.
