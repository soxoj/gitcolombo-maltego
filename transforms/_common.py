"""Shared gitcolombo → Maltego glue: gather emails, weight them, emit entities.

Weight = confidence/importance of the finding (Maltego ranks by it and we also
size the arrow by it). Higher = stronger identity signal.
"""
import os
import re
import shutil
import tempfile

from gitcolombo import (
    GitAnalyst,
    get_gpg_keys_emails,
    search_commits_by_author,
    is_system_email,
    _http_get_json,
    GITHUB_USER_URL,
)

# Importance ladder (see gitcolombo/docs.md for the "why" behind each source).
W_PGP_VERIFIED    = 100  # user-uploaded PGP key, mailbox confirmed by GitHub
W_PROFILE_MATCH   = 90   # commit name == profile name — almost certainly the person
W_PGP_UNVERIFIED  = 85   # user-uploaded PGP key, unconfirmed
W_ALIAS_OVERLAP   = 85   # author/committer mismatch — gitcolombo's core correlation
W_GITHUB_LOGIN    = 80   # email resolved to a real GitHub account
W_TRAILER         = 75   # Signed-off-by / Co-authored-by / ... — added intentionally
W_COMMIT_AUTHOR   = 65
W_COMMIT_COMMITTER = 55
W_SYSTEM          = 20   # noreply / service address — weak but kept as a signal

TRAILER_ROLES = frozenset({
    "signed-off-by", "co-authored-by", "reviewed-by", "tested-by",
    "reported-by", "acked-by", "suggested-by", "cc",
})


def github_token():
    return os.environ.get("GITHUB_TOKEN")


def username_from_url(url):
    """Pull a GitHub username (owner) out of a URL, or fall back to last segment."""
    if not url:
        return None
    m = re.search(r"github\.com[:/]+([^/\s?#]+)", url, re.I)
    if m:
        return m.group(1)
    return (url.strip().strip("/").split("/") or [None])[-1] or None


def _bump(records, email, name, weight, label):
    """Dedup by lowercased email, keep the strongest weight, merge source labels."""
    if not email:
        return
    if is_system_email(email):
        weight = min(weight, W_SYSTEM)
        label += " · noreply"
    key = email.lower()
    r = records.get(key)
    if r is None:
        records[key] = {"email": email, "name": name or "", "weight": weight,
                        "labels": {label}}
        return
    r["labels"].add(label)
    r["weight"] = max(r["weight"], weight)
    if not r["name"] and name:
        r["name"] = name


def gather_account_emails(username, token=None):
    """Mode A: emails behind a single GitHub account (gpg keys + commit search)."""
    records = {}

    profile = _http_get_json(GITHUB_USER_URL.format(nickname=username)) or {}
    profile_name = (profile.get("name") or "").strip().lower()

    for r in get_gpg_keys_emails(username, token=token):
        if r["verified"]:
            _bump(records, r["email"], "", W_PGP_VERIFIED, "PGP verified")
        else:
            _bump(records, r["email"], "", W_PGP_UNVERIFIED, "PGP unverified")

    for r in search_commits_by_author(username, token=token):
        role = r["role"]
        name = r.get("name", "")
        if role in ("author", "committer"):
            weight = W_COMMIT_AUTHOR if role == "author" else W_COMMIT_COMMITTER
            label = f"commit {role}"
        else:
            weight = W_TRAILER
            label = f"trailer:{role}"
        if profile_name and name.strip().lower() == profile_name:
            weight = max(weight, W_PROFILE_MATCH)
            label += " · matches profile name"
        _bump(records, r["email"], name, weight, label)

    return records


def gather_repo_emails(repo_url, token=None):
    """Mode B: every committer of one repository (clone + walk git log)."""
    tmp = tempfile.mkdtemp(prefix="gitcolombo_")
    try:
        analyst = GitAnalyst(repos_dir=tmp)
        analyst.append(repo_url)
        analyst.resolve_persons()

        records = {}
        for p in analyst.persons.values():
            weight = W_COMMIT_AUTHOR if p.as_author else W_COMMIT_COMMITTER
            bits = []
            if p.as_author:
                bits.append(f"author ×{p.as_author}")
            if p.as_committer:
                bits.append(f"committer ×{p.as_committer}")
            if p.github_login:
                weight = max(weight, W_GITHUB_LOGIN)
                bits.append(f"github:{p.github_login}")
            if p.also_known:
                weight = max(weight, W_ALIAS_OVERLAP)
                bits.append("identity overlap")
            _bump(records, p.email, p.name, weight, ", ".join(bits) or "committer")
        return records
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def emit_emails(response, records):
    if not records:
        response.addUIMessage("No emails found.")
        return
    for r in sorted(records.values(), key=lambda x: -x["weight"]):
        entity = response.addEntity("maltego.EmailAddress", r["email"])
        entity.setWeight(r["weight"])
        label = "; ".join(sorted(r["labels"]))
        entity.setLinkLabel(label)
        entity.setLinkThickness(max(1, min(5, round(r["weight"] / 20))))
        if r["name"]:
            entity.addProperty("person_name", "Name", value=r["name"])
        entity.addDisplayInformation(label, "gitcolombo sources")


def investigate_account(response, username):
    username = (username or "").strip()
    if not username:
        response.addUIMessage("Provide a GitHub username / account URL.")
        return
    try:
        emit_emails(response, gather_account_emails(username, github_token()))
    except Exception as exc:  # surface, don't crash the transform
        response.addUIMessage(f"gitcolombo error: {exc}", "PartialError")


def investigate_repo(response, url):
    url = (url or "").strip()
    if "://" not in url:
        response.addUIMessage("Provide a git repository URL (https://...).")
        return
    try:
        emit_emails(response, gather_repo_emails(url, github_token()))
    except Exception as exc:
        response.addUIMessage(f"gitcolombo error: {exc}", "PartialError")


if __name__ == "__main__":
    # Self-check: dedup/weighting + url parsing, no network.
    assert username_from_url("https://github.com/Soxoj") == "Soxoj"
    assert username_from_url("https://github.com/Soxoj/maigret") == "Soxoj"
    assert username_from_url("git@github.com:Soxoj/x.git") == "Soxoj"

    rec = {}
    _bump(rec, "a@x.com", "A", W_COMMIT_AUTHOR, "commit author")
    _bump(rec, "A@X.com", "", W_PGP_VERIFIED, "PGP verified")   # same email, stronger
    assert rec["a@x.com"]["weight"] == W_PGP_VERIFIED
    assert rec["a@x.com"]["labels"] == {"commit author", "PGP verified"}
    assert rec["a@x.com"]["name"] == "A"

    _bump(rec, "bot@users.noreply.github.com", "Bot", W_COMMIT_AUTHOR, "commit author")
    assert rec["bot@users.noreply.github.com"]["weight"] == W_SYSTEM
    print("ok")
