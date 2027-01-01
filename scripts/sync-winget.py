#!/usr/bin/env python3
"""Synchronize verified Scoop Windows releases to the official WinGet repository.

Requires Python 3.9+, GitHub CLI authenticated as firmme and WinGet on Windows.
Dry runs are read-only on GitHub; --submit opens one PR per eligible package.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BUCKET = "firmme/scoop-bucket"
UPSTREAM = "microsoft/winget-pkgs"
FORK = "firmme/winget-pkgs"
SCHEMA = "1.28.0"
# package id, release repo, display name, executable, alias, license, description
PACKAGES = {
    "g-terminal": ("GTerminal", "G-Terminal", "G-Terminal", "g-terminal.exe", "g-terminal", "MIT",
                   "A graphical terminal with tabs, local shells, and remote SSH sessions."),
    "gimage": ("GImage", "GImage", "GImage", "gimage.exe", "gimage", "MIT",
               "Image viewer, editor, converter, and batch renamer for Windows."),
    "repo-berth": ("RepoBerth", "repo-berth", "Repo Berth", "RepoBerth.exe", "repo-berth", "Proprietary",
                   "Desktop manager for Git repositories and multiple GitHub accounts. Requires Git and Microsoft Edge WebView2 Runtime."),
    "gdesk": ("GDesk", "gdesk-client", "GDesk", "GDesk.exe", "gdesk", "Apache-2.0",
              "Remote desktop, remote application, and device management client. Incoming Windows connections require the service to be installed separately in GDesk Diagnostics."),
}

class GitHubError(RuntimeError):
    pass

def api(endpoint, method="GET", data=None, missing=False):
    cmd = ["gh", "api", "--method", method, endpoint]
    if data is not None:
        cmd += ["--input", "-"]
    result = subprocess.run(cmd, input=json.dumps(data) if data is not None else None,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        if missing and "(HTTP 404)" in result.stderr:
            return None
        raise GitHubError(f"{method} {endpoint}: {result.stderr.strip()}")
    return json.loads(result.stdout)

def version_key(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Unexpected version: {version}")
    return tuple(map(int, version.split(".")))

def q(value):
    return json.dumps(value, ensure_ascii=False)

def header(kind):
    return f"# yaml-language-server: $schema=https://aka.ms/winget-manifest.{kind}.{SCHEMA}.schema.json\n\n"

def manifests(pkg, version, url, sha, relative):
    pkgid, repo, name, exe, alias, license, desc = pkg
    identifier = f"firmme.{pkgid}"
    homepage = f"https://github.com/firmme/{repo}"
    common = f"PackageIdentifier: {identifier}\nPackageVersion: {version}\n"
    end = f"ManifestVersion: {SCHEMA}\n"
    return {
        f"{identifier}.yaml": header("version") + common + "DefaultLocale: en-US\nManifestType: version\n" + end,
        f"{identifier}.installer.yaml": header("installer") + common +
            f"InstallerType: zip\nNestedInstallerType: portable\nNestedInstallerFiles:\n  - RelativeFilePath: {q(relative)}\n    PortableCommandAlias: {alias}\nUpgradeBehavior: uninstallPrevious\nInstallers:\n  - Architecture: x64\n    InstallerUrl: {url}\n    InstallerSha256: {sha.upper()}\nManifestType: installer\n" + end,
        f"{identifier}.locale.en-US.yaml": header("defaultLocale") + common + "PackageLocale: en-US\nPublisher: firmme\nPublisherUrl: https://github.com/firmme\n" +
            f"PublisherSupportUrl: {homepage}/issues\nPackageName: {q(name)}\nPackageUrl: {homepage}\nLicense: {license}\n" + (f"LicenseUrl: {homepage}/blob/v{version}/LICENSE\n" if license != "Proprietary" else "") + f"ShortDescription: {q(desc)}\nReleaseNotesUrl: {homepage}/releases/tag/v{version}\nManifestType: defaultLocale\n" + end,
    }

def package_data(name, bucket_dir=None):
    if bucket_dir:
        return json.loads((bucket_dir / "bucket" / (name + ".json")).read_text(encoding="utf-8-sig"))
    entry = api(f"repos/{BUCKET}/contents/bucket/{name}.json")
    return json.loads(base64.b64decode(entry["content"]))

def download_checked(pkg, data, directory):
    pkgid, repo, name, exe, alias, license, desc = pkg
    version = data["version"]
    version_key(version)
    arch = data["architecture"]["64bit"]
    url, sha = arch["url"], arch["hash"].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("Invalid Scoop SHA256")
    # Match only the exact asset in a published, non-draft, non-prerelease GitHub release.
    release = api(f"repos/firmme/{repo}/releases/tags/v{version}")
    if release["draft"] or release["prerelease"] or not release["published_at"]:
        raise ValueError("Release is not a published stable release")
    asset = next((a for a in release["assets"] if a["browser_download_url"] == url), None)
    if asset is None or not url.startswith(f"https://github.com/firmme/{repo}/releases/download/v{version}/") or not url.endswith(".zip"):
        raise ValueError("Scoop URL is not the official Windows ZIP")
    archive = directory / "release.zip"
    h = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"firmme-winget-sync"}), timeout=120) as src, archive.open("wb") as dst:
        while True:
            block = src.read(1024 * 1024)
            if not block:
                break
            dst.write(block)
            h.update(block)
    if h.hexdigest() != sha or archive.stat().st_size != asset["size"]:
        raise ValueError("Release ZIP size or SHA256 does not match")
    relative = "/".join(filter(None, [arch.get("extract_dir"), exe]))
    with zipfile.ZipFile(archive) as z:
        if relative not in z.namelist() or z.namelist().count(relative) != 1:
            raise ValueError(f"Executable not uniquely found at {relative}")
        with z.open(relative) as f:
            if f.read(2) != b"MZ":
                raise ValueError("Expected a Windows executable")
    return url, sha, relative.replace("/", "\\")

def validate(files, folder):
    folder.mkdir(parents=True)
    for name, content in files.items():
        (folder / name).write_text(content, encoding="utf-8")
    if not shutil.which("winget"):
        raise RuntimeError("WinGet is required for manifest validation; run on Windows.")
    result = subprocess.run(["winget", "validate", "--manifest", str(folder), "--disable-interactivity"])
    if result.returncode:
        raise RuntimeError("WinGet manifest validation failed")

def submit(pkg, version, basepath, files, initial):
    pkgid = f"firmme.{pkg[0]}"
    branch = f"winget/sync-{pkg[0].lower()}-{version}"
    # Reuse only the exact matching branch if a previous submission was interrupted.
    ref = api(f"repos/{FORK}/git/ref/heads/{branch}", missing=True)
    if ref is not None:
        for name, content in files.items():
            entry = api(f"repos/{FORK}/contents/{basepath}/{name}?ref={branch}", missing=True)
            if not entry or base64.b64decode(entry["content"]).decode("utf-8") != content:
                raise RuntimeError(f"Existing branch {branch} differs; inspect manually rather than overwrite.")
    else:
        base = api(f"repos/{FORK}/git/ref/heads/master")["object"]["sha"]
        # Use a clean fork base. A fork may lag upstream; only add new manifest paths.
        # Never force-sync a fork, since upstream workflow commits need additional scope.
        parent = api(f"repos/{FORK}/git/commits/{base}")
        compare = api(f"repos/{UPSTREAM}/compare/master...firmme:master?per_page=1")
        if compare["ahead_by"] != 0:
            raise RuntimeError("Fork master has unique commits; review before submitting.")
        tree = api(f"repos/{FORK}/git/trees", "POST", {"base_tree": parent["tree"]["sha"],
                   "tree": [{"path": f"{basepath}/{name}", "mode":"100644", "type":"blob", "content":content} for name, content in files.items()]})
        commit = api(f"repos/{FORK}/git/commits", "POST", {"message": f"Add {pkgid} {version}", "tree": tree["sha"], "parents":[base]})
        api(f"repos/{FORK}/git/refs", "POST", {"ref": f"refs/heads/{branch}", "sha":commit["sha"]})
    existing = api(f"repos/{UPSTREAM}/pulls?state=all&head=firmme:{branch}")
    if existing:
        print(f"Existing PR: {existing[0]['html_url']}")
        return
    title = f"{'New package' if initial else 'New version'}: {pkgid} version {version}"
    body = ("Windows x64 portable ZIP from the publisher's stable GitHub Release. "
            "Verified archive SHA-256, size, exact nested executable path and WinGet manifest validation. "
            "No binaries included. Local installation was not performed; awaiting Microsoft's dynamic validation.")
    pr = api(f"repos/{UPSTREAM}/pulls", "POST", {"title":title,"head":f"firmme:{branch}","base":"master","body":body})
    print(f"Submitted {pr['html_url']}")

def sync(name, args):
    pkg = PACKAGES[name]
    pkgid = f"firmme.{pkg[0]}"
    data = package_data(name, args.bucket_dir)
    version = data["version"]
    target = version_key(version)
    root = f"manifests/f/firmme/{pkg[0]}"
    entries = api(f"repos/{UPSTREAM}/contents/{root}", missing=True)
    initial = entries is None
    if initial and name != args.initial and not args.check_existing:
        print(f"SKIP {pkgid}: first submission pending or not yet merged")
        return
    if entries is not None:
        versions = [version_key(x["name"]) for x in entries if x["type"] == "dir" and re.fullmatch(r"\d+\.\d+\.\d+", x["name"])]
        if versions and max(versions) >= target and not args.check_existing:
            print(f"SKIP {pkgid}: upstream is current or newer")
            return
    # Avoid competing submissions, including open first-version PRs or moderator follow-up.
    import urllib.parse
    query = urllib.parse.quote(f'repo:{UPSTREAM} is:pr is:open in:title "{pkgid}"')
    prs = api(f"search/issues?q={query}&per_page=100")
    if not args.check_existing and any(pkgid.lower() in p["title"].lower() for p in prs["items"]):
        print(f"SKIP {pkgid}: open review exists")
        return
    with tempfile.TemporaryDirectory(prefix="winget-sync-") as td:
        dir = Path(td)
        url, sha, relative = download_checked(pkg, data, dir)
        files = manifests(pkg, version, url, sha, relative)
        validate(files, dir / "manifest")
        print(f"VALIDATED {pkgid} {version}", flush=True)
        if args.submit:
            submit(pkg, version, root + "/" + version, files, initial)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", nargs="+", choices=PACKAGES, default=list(PACKAGES))
    parser.add_argument("--initial", choices=PACKAGES, help="Explicitly allow one never-before-listed package")
    parser.add_argument("--bucket-dir", type=Path, help="Read checked-out Scoop manifests; default uses current GitHub files")
    parser.add_argument("--submit", action="store_true", help="Open PRs after validation; default is dry run")
    parser.add_argument("--check-existing", action="store_true", help="Validate all selected releases even when they are current or pending (dry run only)")
    args = parser.parse_args()
    if args.check_existing and args.submit:
        parser.error("--check-existing is dry-run only")
    failed = []
    for name in args.package:
        try:
            sync(name, args)
        except Exception as exc:
            print(f"ERROR {name}: {exc}", flush=True)
            failed.append(name)
    if failed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
