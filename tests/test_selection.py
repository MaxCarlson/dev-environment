import pytest

from tools.selection import SelectionError, select


def test_lite_includes_compatible_components():
    assert select("termux", "lite") == {"dotfiles", "scripts"}


def test_wsl_lite_does_not_select_unused_shared_packages():
    assert select("wsl", "lite") == {"dotfiles", "scripts"}


def test_excluding_required_dependency_fails():
    with pytest.raises(SelectionError, match="shared-python-modules"):
        select("termux", "custom", include={"scripts"}, exclude={"shared-python-modules"})


def test_incompatible_component_fails():
    with pytest.raises(SelectionError, match="W11-powershell"):
        select("termux", "custom", include={"W11-powershell"})


def test_unknown_component_fails():
    with pytest.raises(SelectionError, match="unknown"):
        select("wsl", "custom", include={"unknown"})


def test_custom_requires_explicit_selection():
    with pytest.raises(SelectionError, match="include"):
        select("wsl", "custom")


def test_explicit_include_and_exclude_conflict():
    with pytest.raises(SelectionError, match="both"):
        select("wsl", "custom", include={"dotfiles"}, exclude={"dotfiles"})


def test_integration_lab_is_excluded_from_normal_installers():
    with pytest.raises(SelectionError, match="unknown"):
        select("wsl", "custom", include={"integration-lab"})
    for platform in ("termux", "wsl", "windows"):
        for profile in ("lite", "full"):
            assert "integration-lab" not in select(platform, profile)
