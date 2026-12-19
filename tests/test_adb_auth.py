import base64
import stat
import struct
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from device import adb_auth, cli


def test_provision_preserves_private_identity_and_restricts_keys(tmp_path, monkeypatch):
    roots = [tmp_path / name for name in ("device", "iris")]
    originals = []
    for root in roots:
        folder = root / ".android"
        folder.mkdir(parents=True)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        private = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        (folder / "adbkey").write_bytes(private)
        originals.append(private)
        raw = base64.b64decode(adb_auth.public_key(private))
        assert len(raw) == 524
        words, inverse = struct.unpack("<II", raw[:8])
        assert words == 64
        assert int.from_bytes(raw[8:264], "little") == key.public_key().public_numbers().n
        assert (inverse * key.public_key().public_numbers().n) % (1 << 32) == (1 << 32) - 1
    monkeypatch.setattr(adb_auth.os, "chown", Mock())
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("must preserve keys")))
    android = tmp_path / "android"
    assert adb_auth.provision(*roots, android) == 2
    target = android / "misc/adb/adb_keys"
    assert target.stat().st_mode & 0o777 == 0o640
    # Files Android writes here later must land in group shell for adbd to read them.
    assert target.parent.stat().st_mode & stat.S_ISGID
    assert len(target.read_text().splitlines()) == 2
    assert adb_auth.provision(*roots, android) == 2
    for root, original in zip(roots, originals, strict=True):
        assert Path(root, ".android/adbkey").read_bytes() == original


def test_provision_refuses_a_key_folder_that_lost_its_setgid_bit(tmp_path, monkeypatch):
    for name in ("device", "iris"):
        folder = tmp_path / name / ".android"
        folder.mkdir(parents=True)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        (folder / "adbkey").write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    monkeypatch.setattr(adb_auth.os, "chown", Mock())
    chmod = Path.chmod
    # The kernel's answer to chmod 2750 without CAP_FSETID on a folder of another group.
    monkeypatch.setattr(Path, "chmod", lambda self, mode: chmod(self, mode & ~stat.S_ISGID))
    android = tmp_path / "android"
    try:
        adb_auth.provision(tmp_path / "device", tmp_path / "iris", android)
    except RuntimeError as exc:
        assert str(exc) == "adb_keys_group_unsafe"
    else:
        raise AssertionError("provision must refuse a folder without setgid")
    assert not (android / "misc/adb/adb_keys").exists()


def devices(state=None):
    listing = "List of devices attached\n" + (f"redroid:5555\t{state}\n" if state else "")
    return subprocess.CompletedProcess([], 0, stdout=listing, stderr="")


@pytest.mark.parametrize("state", ["unauthorized", "offline"])
def test_connect_drops_a_refused_transport_before_reconnecting(monkeypatch, state):
    run = Mock(return_value=devices(state))
    monkeypatch.setattr(cli.subprocess, "run", run)
    monkeypatch.setattr(cli, "adb", Mock(return_value="0"))
    cli.connect()
    commands = [call.args[0] for call in run.call_args_list]
    assert commands == [
        ["adb", "devices"],
        ["adb", "disconnect", "redroid:5555"],
        ["adb", "connect", "redroid:5555"],
    ]


@pytest.mark.parametrize("state", [None, "device"])
def test_connect_keeps_a_working_transport(monkeypatch, state):
    run = Mock(return_value=devices(state))
    monkeypatch.setattr(cli.subprocess, "run", run)
    monkeypatch.setattr(cli, "adb", Mock(return_value="0"))
    cli.connect()
    assert ["adb", "disconnect", "redroid:5555"] not in [c.args[0] for c in run.call_args_list]


def test_secure_adb_reboot_recovers_root_only_after_authentication(monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", Mock(return_value=devices("device")))
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    adb = Mock(side_effect=["2000", "restarting adbd as root", "0"])
    monkeypatch.setattr(cli, "adb", adb)
    cli.connect()
    assert ("root",) in [call.args for call in adb.call_args_list]
    adb.reset_mock(side_effect=True)
    adb.return_value = ""
    cli.connect()
    assert ("root",) not in [call.args for call in adb.call_args_list]
