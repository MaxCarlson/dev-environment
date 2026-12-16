"""Build a local allowlisted Termux Lite archive."""

import hashlib
from pathlib import Path, PurePosixPath, PureWindowsPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "config/termux-lite/install.sh": "install.sh",
    "config/termux-lite/zshrc": "config/zshrc",
    "config/termux-lite/tmux.conf": "config/tmux.conf",
    "config/termux-lite/AI_INSTRUCTIONS.md": "AI_INSTRUCTIONS.md",
    "config/termux-lite/README.md": "README.md",
    "config/termux-lite/ATTRIBUTION.md": "ATTRIBUTION.md",
    "tools/termux_clipboard.py": "tools/termux_clipboard.py",
    "tools/safe_zip_for_llms.py": "tools/safe_zip_for_llms.py",
    "upstream/scripts/pyscripts/zip_for_llms.py": "tools/zip_for_llms.py",
}
UPSTREAM_HASHES = {
    "upstream/scripts/pyscripts/zip_for_llms.py": "437b6b93ad1cd898e8df47c5a8f5cb82d7282bb34472e1e04cea496d1992046b",
    # Copied verbatim by the Windows installer; unchanged between W11-powershell 78ac9fc and 6d16d30.
    "upstream/W11-powershell/Modules/SessionTools.psm1": "f651431487120c66dec84dc6535c3ba66b1335f513274e2195ca7c5142190b82",
    "upstream/W11-powershell/Modules/ArgumentHelper.psm1": "77b007e58d38cd3c94fc11150f5f3b128df7ebc4d789a0357887eda26582e8bc",
}


def build(destination):
    sources = []
    targets = set()
    for source, target in sorted(FILES.items()):
        path = ROOT / source
        if ROOT.resolve() not in path.resolve().parents:
            raise ValueError(f"source outside repository: {source}")
        target_path = PurePosixPath(target)
        if (not target_path.parts or target_path.is_absolute() or ".." in target_path.parts
                or "\\" in target or PureWindowsPath(target).drive):
            raise ValueError(f"unsafe archive path: {target}")
        folded_target = str(target_path).casefold()
        if folded_target in targets:
            raise ValueError(f"duplicate archive path: {target}")
        if any(folded_target.startswith(existing + "/") or existing.startswith(folded_target + "/") for existing in targets):
            raise ValueError(f"archive file/directory conflict: {target}")
        targets.add(folded_target)
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError(f"missing regular source: {path}")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError(f"release source is not UTF-8: {source}") from error
        if source in UPSTREAM_HASHES:
            if hashlib.sha256(data).hexdigest() != UPSTREAM_HASHES[source]:
                raise ValueError(f"upstream source does not match pinned revision: {source}")
        sources.append((data, target_path))
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / "termux-lite.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for data, target in sources:
            info = zipfile.ZipInfo(str(PurePosixPath("termux-lite") / target), (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, data)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    return archive


if __name__ == "__main__":
    print(build(ROOT / "dist"))
