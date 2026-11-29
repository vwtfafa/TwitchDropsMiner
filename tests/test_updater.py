from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

import updater
from updater import UpdateInfo, format_release_notes, local_commit_sha
from twitch import Twitch


def test_campaign_detail_sig_changes_with_status() -> None:
    a = {"status": "ACTIVE", "startAt": "1", "endAt": "2", "name": "X", "game": {"id": "9"}}
    b = {**a, "status": "UPCOMING"}
    assert Twitch._campaign_detail_sig(a) != Twitch._campaign_detail_sig(b)
    assert Twitch._campaign_detail_sig(a) == Twitch._campaign_detail_sig(dict(a))


def test_format_release_notes_strips_commit_and_truncates() -> None:
    body = (
        "Reference commit: abcdef1234567890\n\n"
        "- Fix updater restart\n"
        "- Add tray pause\n\n"
        "**Full Changelog**: https://example.com\n"
    )
    notes = format_release_notes(body)
    assert "Reference commit" not in notes
    assert "Full Changelog" not in notes
    assert "Fix updater restart" in notes
    assert "Add tray pause" in notes


def test_update_info_detects_newer_commit(monkeypatch) -> None:
    monkeypatch.setattr("updater.local_commit_sha", lambda: "aaaaaaa")
    info = UpdateInfo(
        published_at="2026-01-01T00:00:00Z",
        remote_sha="bbbbbbb",
        download_url="https://example.com/a.zip",
        asset_name="Twitch.Drops.Miner.Windows.zip",
    )
    assert info.is_newer is True


def test_update_info_same_short_sha_is_not_newer(monkeypatch) -> None:
    monkeypatch.setattr("updater.local_commit_sha", lambda: "abcdef1")
    info = UpdateInfo(
        published_at="2026-01-01T00:00:00Z",
        remote_sha="abcdef1234567890",
        download_url="https://example.com/a.zip",
        asset_name="Twitch.Drops.Miner.Windows.zip",
    )
    assert info.is_newer is False


def test_local_commit_sha_parses_dev_version(monkeypatch) -> None:
    monkeypatch.setattr("updater.__version__", "16.dev.deadbeef")
    assert local_commit_sha() == "deadbeef"


def test_apply_update_preserves_installed_exe_path_when_name_changes(
    monkeypatch, tmp_path: Path
) -> None:
    install_dir = tmp_path / "install"
    install_dir.mkdir()
    old_exe = install_dir / "Twitch Drops Miner (by DevilXD).exe"
    old_exe.write_bytes(b"old")
    zip_path = tmp_path / "_update_download.zip"
    with ZipFile(zip_path, "w") as archive:
        archive.writestr(
            "Twitch Drops Miner/Twitch Drops Miner (vwtfafa fork).exe",
            b"new",
        )

    monkeypatch.setattr(updater, "IS_PACKAGED", True)
    monkeypatch.setattr(updater, "IS_APPIMAGE", False)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    monkeypatch.setattr(updater, "WORKING_DIR", install_dir)
    monkeypatch.setattr(updater, "SELF_PATH", old_exe)
    monkeypatch.setattr(updater, "UPDATE_SUCCESS_PATH", install_dir / ".update_success")
    monkeypatch.setattr(updater, "UPDATE_NOTES_PATH", install_dir / ".update_notes")
    monkeypatch.setattr(updater, "UPDATE_LOG_PATH", install_dir / "_update_apply.log")
    monkeypatch.setattr(updater.subprocess, "Popen", lambda *args, **kwargs: None)

    updater.apply_windows_update(zip_path, remote_sha="abcdef1234567890")

    script = (install_dir / "_apply_update.bat").read_text(encoding="utf-8")
    new_exe = install_dir / "_update_extract" / "Twitch Drops Miner" / "Twitch Drops Miner (vwtfafa fork).exe"
    assert new_exe.is_file()
    assert f'copy /y "{install_dir}\\{new_exe.name}" "{old_exe}"' in script
    assert f'start "" "{old_exe}"' in script
