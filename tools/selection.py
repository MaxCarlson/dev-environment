"""Select compatible installation components."""


class SelectionError(ValueError):
    """An installation selection cannot be satisfied."""


COMPATIBLE = {
    "dotfiles": {"termux", "wsl", "windows"},
    "scripts": {"termux", "wsl", "windows"},
    "shared-python-modules": {"termux", "wsl", "windows"},
    "W11-powershell": {"windows"},
    "llm-agent-toolkit": {"wsl", "windows"},
}
DEPENDENCIES = {"scripts": {"shared-python-modules"}}


def select(platform, profile, *, include=None, exclude=None):
    if platform not in {"termux", "wsl", "windows"}:
        raise SelectionError(f"unknown platform: {platform}")
    if profile not in {"lite", "full", "custom"}:
        raise SelectionError(f"unknown profile: {profile}")
    include, exclude = set(include or ()), set(exclude or ())
    unknown = (include | exclude) - COMPATIBLE.keys()
    if unknown:
        raise SelectionError(f"unknown components: {', '.join(sorted(unknown))}")
    if include & exclude:
        raise SelectionError(f"components specified in both include and exclude: {', '.join(sorted(include & exclude))}")
    if profile == "custom" and not include:
        raise SelectionError("custom profile requires include selection")
    if profile == "custom":
        chosen = include.copy()
    elif profile == "lite":
        chosen = {"dotfiles", "scripts"}
        if platform != "termux":
            chosen.add("shared-python-modules")
        if platform == "windows":
            chosen.add("W11-powershell")
        chosen |= include
    else:
        chosen = {name for name, platforms in COMPATIBLE.items() if platform in platforms} | include
    chosen -= exclude
    pending = list(chosen)
    while pending:
        component = pending.pop()
        if platform not in COMPATIBLE[component]:
            raise SelectionError(f"{component} is not supported or not qualified for {platform}")
        # Termux Lite uses the standalone clipboard adapter and packaging script,
        # not the broad scripts installation and its shared Python dependencies.
        dependencies = set() if platform == "termux" and profile == "lite" and component == "scripts" else DEPENDENCIES.get(component, set())
        for dependency in dependencies:
            if dependency in exclude:
                raise SelectionError(f"{component} requires excluded component {dependency}")
            if dependency not in chosen:
                chosen.add(dependency)
                pending.append(dependency)
    return chosen
