from pathlib import Path
import tomllib


def test_preview_manifest_never_initializes_sources_or_executes_install():
    manifest = tomllib.loads((Path(__file__).parents[1] / "manifests/preview.toml").read_text(encoding="utf-8"))
    assert manifest["project"]["submodules"] == "none"
    target = manifest["targets"]["wsl"]
    assert not target.get("install")
    assert target["test"]
    assert all("-x" not in command and "--execute" not in command for command in target["test"])


def test_wsl_lite_manifest_stages_only_required_scripts_source():
    manifest = tomllib.loads((Path(__file__).parents[1] / "manifests/wsl-lite.toml").read_text(encoding="utf-8"))
    assert manifest["project"]["submodules"] == "none"
    assert manifest["project"]["required_submodules"] == ["upstream/scripts"]
    assert manifest["project"]["git_metadata"] is False
    assert manifest["targets"]["wsl"]["install"] == [["bash", "install-wsl.sh", "-p", "lite", "-x"]]
    assert manifest["targets"]["wsl"]["test"]
