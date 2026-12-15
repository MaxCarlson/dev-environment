"""Read-only migration inventory and dry-run cutover/rollback planner."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

try:
    from .windows_install import default_profile_path
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools.windows_install import default_profile_path

REPOS = (
    "dotfiles",
    "scripts",
    "W11-powershell",
    "llm-agent-toolkit",
    "shared-python-modules",
)


def _git_output(repo_path, args, run=None):
    runner = run or subprocess.run
    result = runner(
        ["git", "-C", str(repo_path), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        return None
    return result.stdout


def inspect_checkout(name, legacy_path, target_path, run=None):
    """Inspect a candidate legacy checkout without modifying files or Git state."""
    legacy_path = Path(legacy_path)
    target_path = Path(target_path)
    record = {
        "name": name,
        "legacy_path": str(legacy_path),
        "target_path": str(target_path),
        "exists": legacy_path.exists(),
        "is_symlink": legacy_path.is_symlink(),
        "has_venv": (legacy_path / ".venv").exists(),
        "has_nested_submodules": (legacy_path / ".gitmodules").is_file(),
        "remotes": [],
        "dirty_count": 0,
        "ahead_count": 0,
        "worktree_count": 0,
        "branch": None,
        "head": None,
        "action": "absent",
        "rollback": f"Retain {legacy_path} untouched until cutover is validated and approved.",
    }
    if not legacy_path.exists():
        return record
    if not (legacy_path / ".git").exists():
        record["action"] = "inspect-non-git"
        return record

    branch = _git_output(legacy_path, ["rev-parse", "--abbrev-ref", "HEAD"], run=run)
    head = _git_output(legacy_path, ["rev-parse", "HEAD"], run=run)
    status = _git_output(legacy_path, ["status", "--porcelain"], run=run)
    worktrees = _git_output(legacy_path, ["worktree", "list", "--porcelain"], run=run)
    ahead = _git_output(legacy_path, ["rev-list", "--count", "@{u}..HEAD"], run=run)
    remotes = _git_output(legacy_path, ["remote", "-v"], run=run)

    record["branch"] = branch.strip() if branch else None
    record["head"] = head.strip() if head else None
    if remotes is None:
        record["remotes"] = None
    else:
        seen_remotes = []
        for line in remotes.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                entry = f"{parts[0]}={parts[1]}"
                if entry not in seen_remotes:
                    seen_remotes.append(entry)
        record["remotes"] = seen_remotes
    record["dirty_count"] = len([line for line in status.splitlines() if line.strip()]) if status is not None else None
    record["ahead_count"] = int(ahead.strip()) if ahead is not None and ahead.strip().isdigit() else None
    record["worktree_count"] = (
        len([line for line in worktrees.splitlines() if line.startswith("worktree ")])
        if worktrees is not None
        else None
    )

    if (
        record["branch"] is None
        or record["head"] is None
        or record["remotes"] is None
        or record["dirty_count"] is None
        or record["ahead_count"] is None
        or record["worktree_count"] is None
    ):
        record["action"] = "blocked-unknown-git-state"
    elif record["dirty_count"] > 0 or record["ahead_count"] > 0 or record["worktree_count"] > 1:
        record["action"] = "preserve-active-dev"
    elif record["has_venv"]:
        record["action"] = "stage-and-recreate-venv"
    else:
        record["action"] = "ready-for-approved-cutover"
    return record


def inspect_profile_state(profile_path):
    """Inspect a shell or PowerShell profile for managed blocks and legacy references."""
    profile_path = Path(profile_path)
    info = {
        "path": str(profile_path),
        "exists": profile_path.exists(),
        "is_symlink": profile_path.is_symlink(),
        "is_hardlink": profile_path.stat().st_nlink > 1 if profile_path.exists() and not profile_path.is_symlink() else False,
        "has_managed_block": False,
        "has_w11_bootstrap": False,
    }
    if not profile_path.is_file() or profile_path.is_symlink():
        return info
    text = profile_path.read_text(encoding="utf-8-sig", errors="replace")
    info["has_managed_block"] = "# dev-environment begin" in text and "# dev-environment end" in text
    info["has_w11_bootstrap"] = "W11-POWERSHELL DURABLE BOOTSTRAP PROFILE" in text
    return info


PLATFORM_ACCEPTANCE_MANIFESTS = {
    "termux": ("manifests/termux-lite.toml",),
    "wsl": ("manifests/wsl-lite.toml", "manifests/wsl-full.toml"),
    "windows": ("manifests/windows-lite.toml", "manifests/windows-full.toml"),
}
_OWNED_PROFILE_MARKERS = {
    "termux-lite": Path("tools/termux_clipboard.py"),
    "wsl-lite": Path("tools/wsl_clipboard.py"),
    "windows-lite": Path("tools/windows_clipboard.py"),
}
_WRAPPER_NAMES = ("c2c", "rwc", "gcb", "scb", "otc", "tmuxcp", "zip-for-llms")


def _is_owned_staged_dir(path):
    """Return True only when a directory carries positive dev-environment ownership proof."""
    if (path / ".dev-environment-managed").is_file():
        return True
    marker = _OWNED_PROFILE_MARKERS.get(path.name)
    return marker is not None and (path / marker).is_file()


def load_acceptance_checks(root):
    """Load authoritative qualified acceptance checks directly from candidate manifests."""
    root = Path(root)
    checks = {}
    for target, rel_paths in PLATFORM_ACCEPTANCE_MANIFESTS.items():
        target_checks = {}
        for rel_path in rel_paths:
            manifest_path = root / rel_path
            if not manifest_path.is_file():
                continue
            data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
            target_cfg = data.get("targets", {}).get(target, {})
            if "test" in target_cfg:
                target_checks[rel_path] = target_cfg["test"]
        checks[target] = target_checks
    return checks


def plan_rollback(home, *, profile_path=None, path_entries=None):
    """Build a non-destructive rollback plan distinguishing discovery from positive ownership."""
    home = Path(home)
    share_dir = home / ".local" / "share" / "dev-environment"
    discovered_dirs = []
    owned_rollback_dirs = []
    unowned_discovered_dirs = []
    if share_dir.is_dir() and not share_dir.is_symlink():
        for entry in sorted(share_dir.iterdir()):
            if not entry.is_dir() or entry.is_symlink():
                continue
            if entry.name == "venvs":
                for venv_entry in sorted(entry.iterdir()):
                    if not venv_entry.is_dir() or venv_entry.is_symlink():
                        continue
                    discovered_dirs.append(str(venv_entry))
                    if _is_owned_staged_dir(venv_entry):
                        owned_rollback_dirs.append(str(venv_entry))
                    else:
                        unowned_discovered_dirs.append(str(venv_entry))
            else:
                discovered_dirs.append(str(entry))
                if _is_owned_staged_dir(entry):
                    owned_rollback_dirs.append(str(entry))
                else:
                    unowned_discovered_dirs.append(str(entry))
    bin_dir = home / ".local" / "bin"
    managed_wrappers = []
    if bin_dir.is_dir() and not bin_dir.is_symlink():
        candidates = [name for base in _WRAPPER_NAMES for name in (base, f"{base}.cmd")]
        for name in candidates:
            wrapper = bin_dir / name
            if wrapper.is_file() and not wrapper.is_symlink():
                text = wrapper.read_text(encoding="utf-8", errors="replace")
                if "# dev-environment " in text:
                    managed_wrappers.append(str(wrapper))
    ps_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    profiles = [inspect_profile_state(home / ".zshrc"), inspect_profile_state(ps_profile)]
    entries = path_entries if path_entries is not None else os.environ.get("PATH", "").split(os.pathsep)
    tokens = (*REPOS, "dev-environment")
    matching_path_entries = [
        entry for entry in entries if entry and any(token.lower() in entry.lower() for token in tokens)
    ]
    return {
        "dry_run": True,
        "inventory_authorizes_removal": False,
        "discovered_dirs": discovered_dirs,
        "owned_rollback_dirs": owned_rollback_dirs,
        "unowned_discovered_dirs": unowned_discovered_dirs,
        "managed_wrappers": managed_wrappers,
        "managed_profiles": [p["path"] for p in profiles if p["has_managed_block"]],
        "matching_path_entries": matching_path_entries,
        "steps": [
            "Inventory discovery alone never authorizes removal; keep all existing legacy checkouts, .venv directories, and unowned_discovered_dirs untouched.",
            "Only under explicit approval or authorized rollback, run tools.profile.remove_profile(path) on managed_profiles and remove only positively owned owned_rollback_dirs and managed_wrappers.",
            "Restore original PATH/env entries and do not archive or delete legacy checkouts without separate explicit approval after validated cutover.",
        ],
    }


def build_migration_preview(root, home, *, legacy_base=None, profile_path=None, run=None):
    """Build a non-destructive migration preview and rollback plan."""
    root, home = Path(root), Path(home)
    base = Path(legacy_base) if legacy_base is not None else (home / "src")
    checkouts = [
        inspect_checkout(name, base / name, root / "upstream" / name, run=run)
        for name in REPOS
    ]
    profiles = [inspect_profile_state(home / ".zshrc")]
    ps_profile = Path(profile_path) if profile_path is not None else default_profile_path(home)
    profiles.append(inspect_profile_state(ps_profile))
    rollback_plan = plan_rollback(home, profile_path=ps_profile)
    return {
        "dry_run": True,
        "root": str(root),
        "legacy_base": str(base),
        "checkouts": checkouts,
        "profiles": profiles,
        "matching_path_entries": rollback_plan["matching_path_entries"],
        "rollback_plan": rollback_plan,
        "rollback_steps": rollback_plan["steps"],
        "acceptance_manifests": PLATFORM_ACCEPTANCE_MANIFESTS,
        "acceptance_checks": load_acceptance_checks(root),
    }


def format_migration_preview(preview):
    """Format a migration preview dictionary as human-readable text."""
    lines = [
        "Migration Preview (read-only; no files modified)",
        f"  Target root: {preview['root']}",
        f"  Legacy base: {preview['legacy_base']}",
        "  Checkouts:",
    ]
    for item in preview["checkouts"]:
        dirty = "unknown" if item["dirty_count"] is None else item["dirty_count"]
        ahead = "unknown" if item["ahead_count"] is None else item["ahead_count"]
        worktrees = "unknown" if item["worktree_count"] is None else item["worktree_count"]
        lines.append(
            f"    - {item['name']}: action={item['action']} dirty={dirty} "
            f"ahead={ahead} worktrees={worktrees} venv={item['has_venv']}"
        )
    lines.append("  Profiles:")
    for prof in preview["profiles"]:
        lines.append(
            f"    - {prof['path']}: exists={prof['exists']} managed={prof['has_managed_block']} "
            f"w11_bootstrap={prof['has_w11_bootstrap']}"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-base", type=Path, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    preview = build_migration_preview(root, Path.home(), legacy_base=args.legacy_base)
    if args.as_json:
        print(json.dumps(preview, indent=2))
    else:
        print(format_migration_preview(preview))
    return 0


if __name__ == "__main__":
    sys.exit(main())
