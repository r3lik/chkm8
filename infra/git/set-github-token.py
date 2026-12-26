#!/usr/bin/env python3
"""Store / check r3lik's GitHub container-registry tokens (ghcr.io/r3lik) in the macOS Keychain without them ever appearing on screen or in chat.

  set-github-token.py push     paste the new push token (hidden prompt): classic PAT on r3lik's account, scope write:packages (the Mac pushes images)
  set-github-token.py pull     paste the new pull token (hidden prompt): classic PAT on r3lik's account, scope read:packages (the k3s cluster pulls images)
  set-github-token.py --check  test the stored tokens against the GitHub API (prints login, scopes, expiry only)

Writes with the venv's keyring, the same way the items were created, so git-credential-chkm8 can still read them
without a GUI "allow access?" prompt. Run: ~/chkm8/.venv/bin/python ~/chkm8/infra/git/set-github-token.py push
"""
import getpass
import json
import sys
import urllib.error
import urllib.request

import keyring

ACCOUNT = "r3lik"   # moved off the flagged chkm8-agent account 12-25
ITEMS = {"push": ("chkm8-ghcr-push", {"write:packages"}), "pull": ("chkm8-ghcr-pull", {"read:packages"})}


def check(token):
    req = urllib.request.Request("https://api.github.com/user",
                                 headers={"Authorization": f"token {token}", "User-Agent": "chkm8"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            login = json.load(r).get("login")
            scopes = {s.strip() for s in (r.headers.get("X-OAuth-Scopes") or "").split(",") if s.strip()}
            return True, login, scopes, r.headers.get("github-authentication-token-expiration") or "no expiry"
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read() or b"{}").get("message", "")
        except ValueError:
            msg = ""
        return False, f"HTTP {e.code} {msg}".strip(), set(), ""


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--check":
        for kind, (svc, _) in ITEMS.items():
            t = keyring.get_password(svc, ACCOUNT)
            if not t:
                print(f"{kind}: nothing stored ({svc})")
                continue
            ok, who, scopes, exp = check(t)
            print(f"{kind}: " + (f"OK as {who}, scopes {sorted(scopes)}, expires {exp}" if ok else f"REJECTED ({who})"))
        return
    if arg not in ITEMS:
        sys.exit(__doc__)
    svc, need = ITEMS[arg]
    try:
        token = getpass.getpass(f"Paste the new {arg} token (hidden): ").strip()
    except (EOFError, KeyboardInterrupt):
        token = ""
    if not token:
        sys.exit("nothing entered; Keychain unchanged")
    ok, who, scopes, exp = check(token)
    if not ok:
        sys.exit(f"GitHub rejected it ({who}); Keychain unchanged")
    if who != ACCOUNT:
        sys.exit(f"that token belongs to {who}, not {ACCOUNT}; Keychain unchanged")
    missing = need - scopes - ({"read:packages"} if "write:packages" in scopes else set())
    if missing:
        sys.exit(f"token is missing scopes {sorted(missing)} (has {sorted(scopes)}); Keychain unchanged")
    keyring.set_password(svc, ACCOUNT, token)
    print(f"saved to Keychain {svc}: OK as {who}, scopes {sorted(scopes)}, expires {exp}")


if __name__ == "__main__":
    main()
