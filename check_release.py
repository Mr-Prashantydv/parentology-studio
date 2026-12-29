"""Check the tracked file list without opening private files or printing their names."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def git(*args, stdin=None):
    return subprocess.run(['git', *args], cwd=ROOT, input=stdin, stdout=subprocess.PIPE,
                          check=True).stdout.split(b'\0')[:-1]


def main():
    tracked = git('ls-files', '--stage', '-z')
    unexpected = sum(not entry.startswith((b'100644 ', b'100755 ')) for entry in tracked)
    ignored = git('ls-files', '-ci', '--exclude-per-directory=.gitignore', '-z')
    # Exercise the repository's ignore rules even on a clean checkout.
    examples = (b'data/project.json', b'release/package.zip', b'voice-sample.m4a',
                b'episode.csv', b'session.tokens', b'owner.protected', b'.env',
                b'owner.sqlite3', b'hosts.json', b'.npmrc', b'private.key',
                b'application_default_credentials.json', b'Cloud/Connect.cmd')
    matched = git('-c', 'core.excludesFile='+str(ROOT/'.gitignore'), 'check-ignore',
                  '--no-index', '-z', '--stdin', stdin=b'\0'.join(examples)+b'\0')
    if not tracked or ignored or unexpected or set(matched) != set(examples):
        print(f'Release check failed. {len(ignored)} ignored files tracked, '
              f'{unexpected} special entries, {len(set(examples)-set(matched))} missing exclusions.')
        print('Review the staged paths locally and keep personal files out of Git.')
        return 1
    print(f'Checked {len(tracked)} tracked paths and {len(examples)} example exclusions.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
