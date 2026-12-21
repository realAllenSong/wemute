#!/usr/bin/env python3
"""Copy the latest GitHub release's macOS installers to ModelScope (China mirror).

Mainland visitors download from ModelScope's CDN inside China. The website reads
`latest.json` there and only uses files it lists with a sha256, so a release that is
still uploading falls back to R2 (dl.entropinia.com) and then GitHub. latest.json is
uploaded after the files.

With --appcast, the release's Sparkle appcast is copied too, for in-app updates in
mainland China (src/wemute/update_feeds.py):

  appcast.xml     every download on ModelScope
  appcast-r2.xml  every download on R2 (--r2), served from ModelScope

Only the enclosure URLs change; each item's sparkle:edSignature stays as signed, so
Sparkle verifies the bytes against the app's EdDSA key whichever host serves them.
An item is kept only if its file is on that mirror with the same length; an appcast
without the newest release is not published.

Auth: MODELSCOPE_TOKEN (CI) or the ModelScope login already on this Mac.
Usage: python tools/mirror_modelscope.py --github OWNER/REPO --modelscope OWNER/REPO
          [--tag vX.Y.Z] [--force] [--keep 2] [--assets REGEX]
          [--appcast appcast.xml] [--r2 https://dl.entropinia.com/PRODUCT]
"""
import argparse, hashlib, json, os, re, sys, tempfile, urllib.request

DEFAULT_ASSETS = r"\.(dmg|zip)$"  # installers, not checksums or appcasts
UA = {"User-Agent": "entropinia-mirror"}


def gh(repo, path):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/{path}",
                                 headers={"Accept": "application/vnd.github+json", **UA})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    return json.load(urllib.request.urlopen(req, timeout=60))


def fetch(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def remote_length(url):
    """Content-Length of url (following redirects), or None."""
    try:
        req = urllib.request.Request(url, method="HEAD", headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            return int(r.headers.get("Content-Length") or -1)
    except Exception:
        return None


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


ITEM = re.compile(r"[ \t]*<item\b.*?</item>[ \t]*\n?", re.S)
ENCLOSURE_URL = re.compile(r"""(<enclosure\b[^>]*?\burl\s*=\s*)(["'])([^"']+)\2""", re.S)
LENGTH = re.compile(r"""<enclosure\b[^>]*?\blength\s*=\s*["'](\d+)["']""", re.S)


def rewrite_appcast(xml, github_repo, new_prefix, available, newest_tag):
    """The appcast with GitHub enclosure URLs moved under new_prefix (`<prefix>/<tag>/<name>`).

    available(tag, name, length) says whether the mirror has that file. Items it lacks
    are dropped. Returns None unless the newest release's item survives. Everything else
    in the text, signatures included, is left byte for byte.
    """
    base = f"https://github.com/{github_repo}/releases/download/"
    kept_newest = False

    def item(match):
        nonlocal kept_newest
        block = match.group(0)
        url = ENCLOSURE_URL.search(block)
        length = LENGTH.search(block)
        if not url or not url.group(3).startswith(base) or "edSignature" not in block:
            return ""
        tag, _, name = url.group(3)[len(base):].partition("/")
        if not name or "/" in name or not available(tag, name, int(length.group(1)) if length else None):
            return ""
        kept_newest = kept_newest or tag == newest_tag
        new_url = f"{new_prefix.rstrip('/')}/{tag}/{name}"
        return block[:url.start(3)] + new_url + block[url.end(3):]

    out = ITEM.sub(item, xml)
    return out if kept_newest else None


def mirror_files(a, api, rel, resolve):
    tag = rel["tag_name"]
    want = re.compile(a.assets, re.I)
    assets = [x for x in rel["assets"] if want.search(x["name"])]
    if not assets:
        sys.exit(f"{tag}: no assets match {a.assets}")
    try:
        old = json.loads(fetch(resolve + "latest.json"))
    except Exception:
        old = {}
    if old.get("tag") == tag and all(x["name"] in old.get("assets", {}) for x in assets) and not a.force:
        print(f"{tag} installers already on ModelScope")
        return

    manifest = {"tag": tag, "source": rel["html_url"], "assets": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for x in assets:
            local = os.path.join(tmp, x["name"])
            print(f"download {x['name']} ({x['size']} bytes)", flush=True)
            urllib.request.urlretrieve(x["browser_download_url"], local)
            digest = sha256(local)
            want_sha = (x.get("digest") or "").removeprefix("sha256:")
            if os.path.getsize(local) != x["size"] or (want_sha and want_sha != digest):
                sys.exit(f"{x['name']}: size or sha256 does not match GitHub; not uploading")
            remote = f"{tag}/{x['name']}"
            print(f"upload {remote}", flush=True)
            api.upload_file(repo_id=a.modelscope, path_or_fileobj=local, path_in_repo=remote,
                            commit_message=f"{tag}: {x['name']}")
            manifest["assets"][x["name"]] = {"url": resolve + remote, "size": x["size"], "sha256": digest}
            os.remove(local)

        mpath = os.path.join(tmp, "latest.json")
        with open(mpath, "w") as f:
            json.dump(manifest, f, indent=2)
        api.upload_file(repo_id=a.modelscope, path_or_fileobj=mpath, path_in_repo="latest.json",
                        commit_message=f"latest.json -> {tag}")

    try:  # housekeeping: keep the newest releases only; never fail the mirror for it
        recent = [r["tag_name"] for r in gh(a.github, "releases?per_page=20")
                  if not r["draft"] and not r["prerelease"]][:a.keep]
        files = api.get_model_files(a.modelscope, recursive=True)
        tops = {f["Path"].split("/")[0] for f in files if "/" in f["Path"]}
        for t in sorted(tops - set(recent) - {tag}):
            paths = [f["Path"] for f in files if f["Path"].startswith(t + "/") and f.get("Type") != "tree"]
            if paths:
                api.delete_files(a.modelscope, file_paths=paths, commit_message=f"remove {t}")
            print(f"removed {t}")
    except Exception as e:
        print(f"prune skipped: {e!r}")


def mirror_appcasts(a, api, resolve):
    """appcast.xml (ModelScope downloads) and appcast-r2.xml (R2 downloads), if changed."""
    latest = gh(a.github, "releases/latest")
    source = next((x for x in latest["assets"] if x["name"] == a.appcast), None)
    if not source:
        print(f"{latest['tag_name']}: no {a.appcast}; appcasts left as they are")
        return
    xml = fetch(source["browser_download_url"]).decode("utf-8")
    on_ms = {f["Path"]: f.get("Size") for f in api.get_model_files(a.modelscope, recursive=True)
             if f.get("Type") != "tree"}

    def ms_has(tag, name, length):
        size = on_ms.get(f"{tag}/{name}")
        return size is not None and (length is None or int(size) == length)

    def r2_has(tag, name, length):
        size = remote_length(f"{a.r2.rstrip('/')}/{tag}/{name}")
        return size is not None and size >= 0 and (length is None or size == length)

    targets = [("appcast.xml", resolve.rstrip("/"), ms_has)]
    if a.r2:
        targets.append(("appcast-r2.xml", a.r2, r2_has))
    with tempfile.TemporaryDirectory() as tmp:
        for filename, prefix, has in targets:
            text = rewrite_appcast(xml, a.github, prefix, has, latest["tag_name"])
            if text is None:
                print(f"{filename}: {latest['tag_name']} is not on that mirror yet; not published")
                continue
            try:
                current = fetch(resolve + filename).decode("utf-8")
            except Exception:
                current = None
            if current == text:
                print(f"{filename} up to date")
                continue
            path = os.path.join(tmp, filename)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            api.upload_file(repo_id=a.modelscope, path_or_fileobj=path, path_in_repo=filename,
                            commit_message=f"{filename} -> {latest['tag_name']}")
            print(f"{filename} published: {resolve}{filename}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--github", required=True, help="OWNER/REPO whose releases are mirrored")
    ap.add_argument("--modelscope", required=True, help="OWNER/REPO on modelscope.cn")
    ap.add_argument("--tag")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--keep", type=int, default=2, help="releases kept on the mirror")
    ap.add_argument("--assets", default=DEFAULT_ASSETS, help="regex of release files to mirror")
    ap.add_argument("--appcast", help="Sparkle appcast release file to copy (e.g. appcast.xml)")
    ap.add_argument("--r2", help="R2 prefix holding <tag>/<file>, for appcast-r2.xml")
    a = ap.parse_args()
    resolve = f"https://modelscope.cn/models/{a.modelscope}/resolve/master/"

    from modelscope.hub.api import HubApi
    api = HubApi()
    if os.environ.get("MODELSCOPE_TOKEN"):
        api.login(os.environ["MODELSCOPE_TOKEN"])

    rel = gh(a.github, f"releases/tags/{a.tag}") if a.tag else gh(a.github, "releases/latest")
    mirror_files(a, api, rel, resolve)
    if a.appcast:
        mirror_appcasts(a, api, resolve)
    print(f"{rel['tag_name']} mirrored: {resolve}latest.json")


if __name__ == "__main__":
    main()
