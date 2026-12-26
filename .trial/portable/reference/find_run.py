"""Wait for the matching proved draft. Never make that workflow wait for us."""
import json
import os
import re
import subprocess
import time


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], timeout=30))


def ready(repo, tag, sha, query=api):
    root = f"repos/{repo}/actions"
    data = query(f"{root}/runs?event=push&head_sha={sha}&per_page=100")
    runs = [r for r in data["workflow_runs"]
            if r["path"] == ".github/workflows/release.yml"
            and r["head_branch"] == tag and r["head_sha"] == sha and r["event"] == "push"
            and r["repository"]["full_name"] == r["head_repository"]["full_name"] == repo]
    if not runs:
        return None
    run, = runs
    if run["conclusion"] not in (None, "success"):
        raise ValueError("proved release failed")
    number = run["id"]
    jobs = query(f"{root}/runs/{number}/attempts/{run['run_attempt']}/jobs?per_page=100")["jobs"]
    drafts = [job["conclusion"] for job in jobs if job["name"] == "draft"]
    if drafts == ["success"]:
        return number
    if drafts not in ([], [None]) or run["conclusion"]:
        raise ValueError("no successful proved draft")
    return None


if __name__ == "__main__":
    env = os.environ
    tag = env["GITHUB_REF_NAME"]
    if (env["GITHUB_EVENT_NAME"] != "push" or env["GITHUB_REF_TYPE"] != "tag"
            or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)):
        raise ValueError("expected a release tag")
    for _ in range(170):
        number = ready(env["GITHUB_REPOSITORY"], tag, env["GITHUB_SHA"])
        if number:
            with open(env["GITHUB_OUTPUT"], "a") as out:
                print(f"run={number}", file=out)
            break
        time.sleep(30)
    else:
        raise SystemExit("proved draft not ready")
