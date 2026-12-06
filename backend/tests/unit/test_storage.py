from pathlib import Path

import pytest

from app.infra.storage import LocalStorage


def test_rejects_path_traversal(tmp_path):
    store = LocalStorage(tmp_path)
    with pytest.raises(ValueError):
        store.save_file("../secret.pdf", b"%PDF")


def test_roundtrip(tmp_path):
    store = LocalStorage(tmp_path)
    store.save_file("a/b/file.pdf", b"%PDF-hi")
    assert store.get_file("a/b/file.pdf") == b"%PDF-hi"
    assert Path(store.get_url("a/b/file.pdf")).exists()
