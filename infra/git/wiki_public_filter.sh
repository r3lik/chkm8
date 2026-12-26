#!/bin/bash
# git clean filter for chkm8-wiki markdown ("wikipublic"): first the usual redact clean (private values ->
# <redacted:...> placeholders), then wiki_scrub.py drops the trading account's live state (balances, positions,
# sizes, the "Our book" section) so only market notes reach the public repo. The file on disk keeps everything:
# the daily digest emails are rendered from it. Smudge is plain `redact smudge`.
set -o pipefail
here="$(cd "$(dirname "$0")" && pwd)"
"$here/redact" clean | /usr/bin/python3 "$here/wiki_scrub.py"
