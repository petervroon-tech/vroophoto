#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

APP_NAME = "Vroonphoto"
DEFAULT_VERSION = "1.0.0"


def get_git_hash() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except Exception:
        return "online"


def update_version(ci_mode: bool = False, sha: str = "", build_num: str = "") -> dict:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    version_path = os.path.join(base_dir, "version.json")
    data = {}
    if os.path.exists(version_path):
        try:
            with open(version_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass

    data["app_name"] = APP_NAME
    data["version"] = data.get("version", DEFAULT_VERSION)
    cur = int(data.get("build", 1))
    if build_num:
        try:
            data["build"] = int(build_num)
        except ValueError:
            data["build"] = cur + 1
    elif ci_mode:
        data["build"] = cur + 1
    else:
        data["build"] = cur

    data["git_hash"] = sha[:7] if sha else get_git_hash()
    data["timestamp"] = datetime.now(timezone.utc).isoformat()

    with open(version_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return data


def sync_uploads_into_archive():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    archive_path = os.path.join(base_dir, "data", "archive.json")
    if not os.path.exists(archive_path):
        return
    try:
        sys.path.insert(0, os.path.join(base_dir, "scripts"))
        from fetch_archive import scan_local_uploads
        with open(archive_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        before = len(data.get("items", []))
        items = scan_local_uploads(base_dir, data.get("items", []))
        if len(items) != before:
            items.sort(key=lambda x: x["date"], reverse=True)
            data["items"] = items
            data["total"] = len(items)
            data["photos"] = sum(1 for i in items if i["type"] == "photo")
            data["videos"] = sum(1 for i in items if i["type"] == "video")
            data["generated_at"] = datetime.now(timezone.utc).isoformat()
            with open(archive_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Kon uploads/ niet synchroniseren: {e}")


def verify_assets() -> bool:
    required = ["index.html", "app.js", "style.css", "version.json", "data/archive.json", "README.md"]
    base = os.path.dirname(os.path.abspath(__file__))
    ok = True
    for req in required:
        p = os.path.join(base, req)
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            print(f"❌ Bestand ontbreekt of is leeg: {req}")
            ok = False
        else:
            print(f"  ✓ {req:<18} ({os.path.getsize(p)/1024:.1f} KB)")
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vroonphoto release & integriteitsbuilder")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--sha", default="")
    parser.add_argument("--build", dest="build_num", default="")
    args = parser.parse_args()

    sync_uploads_into_archive()
    v = update_version(ci_mode=args.ci, sha=args.sha, build_num=args.build_num)
    print(f"✅ version.json bijgewerkt: {v['app_name']} v{v['version']} Build {v['build']} ({v['git_hash']})")
    if not verify_assets():
        sys.exit(1)
