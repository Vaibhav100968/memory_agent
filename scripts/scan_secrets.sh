#!/bin/sh
# Fails if any git-tracked/staged file looks like it contains a secret, or if .env/.db files are tracked.
cd "$(git rev-parse --show-toplevel)" || exit 1
bad=0
if git ls-files --cached | grep -E '(^|/)\.env$|\.db$|\.sqlite3?$|\.pem$'; then
  echo "ERROR: sensitive file tracked"; bad=1
fi
if git grep -nIE 'sk-ant-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|api[_-]?key *= *[A-Za-z0-9_-]{20,}' -- . ':!scripts/scan_secrets.sh' >/dev/null 2>&1; then
  git grep -nIE 'sk-ant-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}' -- . ':!scripts/scan_secrets.sh' | sed 's/\(.\{60\}\).*/\1.../'
  echo "ERROR: secret-looking string in tracked files"; bad=1
fi
[ $bad -eq 0 ] && echo "secret scan: clean"
exit $bad
