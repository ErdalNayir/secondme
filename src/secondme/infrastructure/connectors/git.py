"""Git operations for SecondMe (clone, pull, status, diff, commit, branch, push, log).

How the credential reaches git — safely:
  * Passed through GIT_CONFIG_COUNT/KEY/VALUE environment variables as
    `http.<https://host/>.extraHeader`, so it applies ONLY to that host. It never appears
    in the remote URL, in .git/config, or on the command line (process list).
  * `credential.helper` is cleared for these calls, so nothing is cached or written.
  * GIT_ALLOW_PROTOCOL limits transports (https by default) — no file://, ext::, ssh tricks.
  * GIT_TERMINAL_PROMPT=0: never blocks waiting for a password.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

PROTECTED_BRANCHES = {"main", "master", "develop", "release", "production", "prod"}


class GitError(RuntimeError):
    pass


class GitRunner:
    def __init__(self, allowed_protocols: str = "https", timeout: int = 600):
        self._protocols = allowed_protocols
        self._timeout = timeout

    # -- core -------------------------------------------------------------------

    def run(self, args: list[str], cwd: Path | None, auth: dict | None = None, identity: dict | None = None) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
        env.update({"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ALLOW_PROTOCOL": self._protocols})
        config = [("credential.helper", "")]
        if auth and auth.get("host") and auth.get("header"):
            config.append((f"http.{auth['host']}.extraHeader", auth["header"]))
        env["GIT_CONFIG_COUNT"] = str(len(config))
        for index, (key, value) in enumerate(config):
            env[f"GIT_CONFIG_KEY_{index}"], env[f"GIT_CONFIG_VALUE_{index}"] = key, value
        prefix = []
        if identity and identity.get("email"):
            prefix = ["-c", f"user.name={identity.get('name') or identity['email']}", "-c", f"user.email={identity['email']}"]
        try:
            done = subprocess.run(["git", *prefix, *args], cwd=cwd, env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=self._timeout)
        except FileNotFoundError as exc:
            raise GitError("git is not installed on this computer") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitError(f"git {args[0]} timed out after {self._timeout}s") from exc
        output = (done.stdout + ("\n" + done.stderr if done.stderr.strip() else "")).strip()
        if auth and auth.get("header"):
            output = output.replace(auth["header"], "***")  # never echo the credential back
        if done.returncode != 0:
            raise GitError(output[-2000:] or f"git {args[0]} failed ({done.returncode})")
        return output

    def _repo(self, folder: str) -> Path:
        path = Path(folder).expanduser().resolve()
        if not (path / ".git").exists():
            raise GitError(f"{path} is not a git repository")
        return path

    # -- operations ----------------------------------------------------------------

    def clone(self, url: str, folder: str, branch: str = "", auth: dict | None = None) -> dict:
        parsed = urlparse(url)
        if parsed.scheme not in self._protocols.split(":"):
            raise GitError(f"Only {self._protocols} clone URLs are allowed")
        if parsed.password:
            raise GitError("Remove the password from the URL — SecondMe adds the credential securely")
        if parsed.username:  # e.g. https://org@dev.azure.com/...: the user part is not needed
            url = parsed._replace(netloc=parsed.netloc.split("@", 1)[1]).geturl()
        target = Path(folder).expanduser().resolve()
        if target.exists() and any(target.iterdir()):
            raise GitError(f"{target} already exists and is not empty")
        target.parent.mkdir(parents=True, exist_ok=True)
        args = ["clone", "--", url, str(target)] if not branch else ["clone", "--branch", branch, "--", url, str(target)]
        output = self.run(args, None, auth)
        return {"folder": str(target), "branch": self.current_branch(str(target)), "output": output[-1500:]}

    def current_branch(self, folder: str) -> str:
        return self.run(["rev-parse", "--abbrev-ref", "HEAD"], self._repo(folder))

    def remote_url(self, folder: str) -> str:
        try:
            return self.run(["remote", "get-url", "origin"], self._repo(folder))
        except GitError:
            return ""

    def status(self, folder: str) -> dict:
        repo = self._repo(folder)
        short = self.run(["status", "--short", "--branch"], repo)
        lines = short.splitlines()
        return {"folder": str(repo), "branch": self.current_branch(folder), "summary": lines[0] if lines else "",
                "changes": lines[1:200], "clean": len(lines) <= 1}

    def diff(self, folder: str) -> dict:
        repo = self._repo(folder)
        return {"stat": self.run(["diff", "HEAD", "--stat"], repo)[-4000:],
                "patch": self.run(["diff", "HEAD"], repo)[:20000]}

    def log(self, folder: str, limit: int = 10) -> list[dict]:
        out = self.run(["log", f"-{max(1, min(limit, 50))}", "--pretty=format:%h\x1f%an\x1f%ar\x1f%s"], self._repo(folder))
        return [dict(zip(("sha", "author", "when", "subject"), line.split("\x1f"), strict=False)) for line in out.splitlines() if line]

    def pull(self, folder: str, auth: dict | None = None) -> dict:
        return {"output": self.run(["pull", "--ff-only"], self._repo(folder), auth)[-3000:],
                "branch": self.current_branch(folder)}

    def create_branch(self, folder: str, name: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9._/-]{1,100}", name) or name.startswith("-") or ".." in name:
            raise GitError("Invalid branch name")
        self.run(["checkout", "-b", name], self._repo(folder))
        return {"branch": name}

    def commit(self, folder: str, message: str, identity: dict | None = None) -> dict:
        if not message.strip():
            raise GitError("A commit message is required")
        repo = self._repo(folder)
        self.run(["add", "-A"], repo)
        if not self.run(["status", "--porcelain"], repo):
            return {"committed": False, "output": "Nothing to commit"}
        has_identity = True
        try:
            self.run(["config", "user.email"], repo)
        except GitError:
            has_identity = False
        output = self.run(["commit", "-m", message], repo, identity=None if has_identity else identity)
        return {"committed": True, "sha": self.run(["rev-parse", "--short", "HEAD"], repo), "output": output[-1500:]}

    def push(self, folder: str, auth: dict | None = None, allow_protected: bool = False) -> dict:
        branch = self.current_branch(folder)
        if branch in PROTECTED_BRANCHES and not allow_protected:
            raise GitError(f"Pushing to '{branch}' must be done from the Repos page (protected branch). "
                           "Create a feature branch for automated pushes.")
        output = self.run(["push", "--set-upstream", "origin", branch], self._repo(folder), auth)
        return {"branch": branch, "output": output[-2000:]}


def host_of(url: str) -> str:
    """https://github.com/org/repo.git -> https://github.com/ (what auth headers are scoped to)."""
    parsed = urlparse(url)
    if not (parsed.scheme and parsed.hostname):
        return ""
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{parsed.hostname}{port}/"
