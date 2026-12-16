import json

import pytest

from tools import user_path


class MemoryStore:
    kind = "memory"

    def __init__(self, value=None, value_type=None):
        self.value, self.value_type, self.writes = value, value_type, 0

    def get(self):
        return self.value, self.value_type

    def set(self, value, value_type=None):
        self.value, self.value_type, self.writes = value or None, value_type, self.writes + 1


def test_add_appends_once_preserves_order_and_records_ownership(tmp_path):
    store = MemoryStore(r"C:\a;C:\b;%USERPROFILE%\x", 2)
    state = tmp_path / "state.json"
    entry = r"C:\Users\u\.local\bin"
    assert user_path.add_owned_entry(store, state, entry) is True
    assert store.value == rf"C:\a;C:\b;%USERPROFILE%\x;{entry}"
    assert store.value_type == 2  # REG_EXPAND_SZ preserved
    assert json.loads(state.read_text())["addedPathEntries"] == [entry]
    assert user_path.add_owned_entry(store, state, entry.upper() + "\\") is False
    assert store.writes == 1


def test_preexisting_entry_is_never_claimed_or_removed(tmp_path):
    entry = r"C:\Users\u\.local\bin"
    store = MemoryStore(rf"C:\a;{entry}")
    state = tmp_path / "state.json"
    assert user_path.add_owned_entry(store, state, entry) is False
    assert not state.exists()
    assert user_path.remove_owned_entry(store, state, entry) is False
    assert store.value == rf"C:\a;{entry}"


def test_remove_only_removes_owned_entry_and_preserves_neighbours(tmp_path):
    entry = r"C:\Users\u\.local\bin"
    store = MemoryStore(r"C:\a;C:\b")
    state = tmp_path / "state.json"
    user_path.add_owned_entry(store, state, entry)
    store.value += r";C:\later"
    assert user_path.remove_owned_entry(store, state, entry) is True
    assert store.value == r"C:\a;C:\b;C:\later"
    assert not state.exists()
    assert user_path.remove_owned_entry(store, state, entry) is False


def test_empty_user_path_round_trip(tmp_path):
    entry = r"C:\Users\u\.local\bin"
    store = MemoryStore(None)
    state = tmp_path / "state.json"
    assert user_path.add_owned_entry(store, state, entry) is True
    assert store.value == entry
    assert user_path.remove_owned_entry(store, state, entry) is True
    assert store.value is None


def test_plan_does_not_mutate_store_or_state(tmp_path):
    store = MemoryStore(r"C:\a")
    state = tmp_path / "state.json"
    assert user_path.plan_add(store, state, r"C:\x")["action"] == "append"
    assert store.writes == 0 and not state.exists()


def test_malformed_state_fails_closed_without_writing(tmp_path):
    state = tmp_path / "state.json"
    state.write_text("{not json", encoding="utf-8")
    store = MemoryStore(r"C:\a")
    with pytest.raises(user_path.UserPathError):
        user_path.add_owned_entry(store, state, r"C:\x")
    assert store.writes == 0


def test_failed_store_write_rolls_back_ownership(tmp_path):
    class Failing(MemoryStore):
        def set(self, value, value_type=None):
            raise OSError("denied")

    state = tmp_path / "state.json"
    with pytest.raises(OSError):
        user_path.add_owned_entry(Failing(r"C:\a"), state, r"C:\x")
    assert not state.exists()


def test_file_store_matches_dotfiles_test_store_shape(tmp_path):
    store = user_path.FileStore(tmp_path / "env.json")
    assert store.get() == (None, None)
    user_path.add_owned_entry(store, tmp_path / "s.json", r"C:\x")
    assert json.loads((tmp_path / "env.json").read_text())["Path"] == r"C:\x"


def test_resolve_store_never_selects_registry_for_fixture_home(tmp_path, monkeypatch):
    monkeypatch.delenv(user_path.TEST_STORE_ENV, raising=False)
    assert user_path.resolve_store(tmp_path) is None
    monkeypatch.setenv(user_path.TEST_STORE_ENV, str(tmp_path / "e.json"))
    assert user_path.resolve_store(tmp_path).kind == "file"
