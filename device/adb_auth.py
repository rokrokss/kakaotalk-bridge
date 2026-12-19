"""Provision only the two collector ADB identities before Android starts."""

import base64
import os
import stat
import struct
import subprocess
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def public_key(private):
    key = serialization.load_pem_private_key(private, password=None)
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size != 2048:
        raise ValueError("ADB requires a 2048-bit RSA identity")
    numbers = key.public_key().public_numbers()
    n, e = numbers.n, numbers.e
    encoded = (
        struct.pack("<II", 64, -pow(n, -1, 1 << 32) % (1 << 32))
        + n.to_bytes(256, "little")
        + pow(2, 4096, n).to_bytes(256, "little")
        + struct.pack("<I", e)
    )
    return base64.b64encode(encoded).decode()


def client_key(root):
    directory = Path(root) / ".android"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    private = directory / "adbkey"
    if not private.exists():
        # Local generation only: no daemon, device connection or key in command arguments.
        subprocess.run(["adb", "keygen", str(private)], check=True, capture_output=True)
    private.chmod(0o600)
    public = public_key(private.read_bytes())
    (directory / "adbkey.pub").write_text(public + " kakaotalk-bridge\n")
    return public


def provision(device="/device-state", iris="/iris-state", android="/android-data"):
    keys = sorted({client_key(device), client_key(iris)})
    target = Path(android) / "misc/adb"
    target.mkdir(mode=0o2750, parents=True, exist_ok=True)
    os.chown(target, 1000, 2000)
    target.chmod(0o2750)
    # Android's key store rewrites adb_keys as system, and adbd reads it as shell: only the
    # setgid bit puts the new file in group shell. chmod drops the bit without an error when
    # the caller lacks CAP_FSETID, after which adbd refuses every key once Android rewrites.
    if not target.stat().st_mode & stat.S_ISGID:
        raise RuntimeError("adb_keys_group_unsafe")
    staged = target / "adb_keys.bridge-next"
    with staged.open("w") as output:
        output.write("".join(key + " kakaotalk-bridge\n" for key in keys))
    os.chown(staged, 1000, 2000)
    staged.chmod(0o640)
    staged.replace(target / "adb_keys")
    return len(keys)


if __name__ == "__main__":
    from device.messages import message

    os.umask(0o077)
    try:
        count = provision()
    except RuntimeError as exc:
        raise SystemExit(message(exc)) from None
    print(f"ADB 인증 준비 완료: 수집기 키 {count}개, 개인 키는 유지했습니다.")
