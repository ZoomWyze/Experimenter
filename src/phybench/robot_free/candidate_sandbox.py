"""Linux kernel boundary installed before importing any candidate code.

Landlock restricts filesystem access; seccomp permits only the system calls
needed by a single-process Python numerical policy. There is no unsafe fallback.
This file is copied into the worker directory and has no benchmark imports.
"""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import resource
import sys
import sysconfig
from pathlib import Path


def confine(workspace: Path, numerical_packages=()) -> None:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise RuntimeError("candidate isolation requires Linux x86_64")
    libc = ctypes.CDLL(None, use_errno=True)

    def check(value):
        if value < 0:
            raise OSError(ctypes.get_errno(), "candidate isolation unavailable")
        return value

    # Deny ptrace/core dumps before the candidate's first instruction.
    check(libc.prctl(4, 0, 0, 0, 0))  # PR_SET_DUMPABLE
    check(libc.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    # Numerical extensions are loaded with one BLAS thread before confinement.
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)

    abi = check(libc.syscall(444, 0, 0, 1))  # landlock_create_ruleset VERSION
    if abi < 3:
        raise RuntimeError("candidate isolation requires Landlock ABI >= 3")
    # All filesystem rights through TRUNCATE (ABI 3). Newer rights are not
    # granted, and seccomp separately forbids device, network and IPC creation.
    handled = (1 << 15) - 1
    ruleset_attr = ctypes.c_uint64(handled)
    ruleset = check(libc.syscall(444, ctypes.byref(ruleset_attr), 8, 0))

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    def allow(path: Path, rights: int):
        if not path.exists():
            return
        fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
        try:
            if not path.is_dir():
                rights &= (1 << 0) | (1 << 1) | (1 << 2) | (1 << 14)
            rule = PathRule(rights, fd)
            check(libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0))
        finally:
            os.close(fd)

    try:
        allow(workspace, handled & ~(1 << 0))  # scratch: no execution
        # Grant individual stdlib entries, never site-packages or the enclosing
        # interpreter directory (which may also contain environment secrets).
        stdlib = Path(sysconfig.get_path("stdlib")).resolve()
        for entry in stdlib.iterdir():
            if entry.name in {"site-packages", "dist-packages"} or entry.is_symlink():
                continue
            allow(entry, (1 << 2) | (1 << 3))  # READ_FILE | READ_DIR
        # NumPy lazily imports modules (e.g. ma during median). Authorize only
        # its trusted package and bundled libraries, never their parent folder.
        for entry in numerical_packages:
            allow(entry, (1 << 2) | (1 << 3))
        for path in ("/dev/null", "/dev/urandom"):
            allow(Path(path), 1 << 2)
        check(libc.syscall(446, ruleset, 0))
    finally:
        os.close(ruleset)

    class Filter(ctypes.Structure):
        _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                    ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint32)]

    class Program(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Filter))]

    # x86_64 syscall numbers. No exec, clone/fork, signal delivery, ptrace,
    # process_vm_*, socket, mount, bpf, io_uring or namespace syscalls. Checking
    # the audit architecture also blocks alternate ABI syscall bypasses.
    allowed = {
        0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
        17, 18, 19, 20, 21, 23, 24, 25, 28, 32, 33, 35, 39, 60, 63,
        72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 87,
        89, 95, 96, 97, 98, 99, 100, 102, 104, 107, 108, 110, 131,
        137, 138, 158, 186, 202, 204, 217, 218, 228, 230, 231,
        257, 258, 262, 263, 264, 267, 270, 271, 273, 280, 292, 293,
        318, 332, 334, 436,
    }
    instructions = [Filter(0x20, 0, 0, 4), Filter(0x15, 1, 0, 0xC000003E),
                    Filter(0x06, 0, 0, 0x80000000), Filter(0x20, 0, 0, 0)]
    for number in sorted(allowed):
        instructions.extend((Filter(0x15, 0, 1, number), Filter(0x06, 0, 0, 0x7FFF0000)))
    instructions.append(Filter(0x06, 0, 0, 0x00050000 | errno.EPERM))
    array = (Filter * len(instructions))(*instructions)
    program = Program(len(array), array)
    check(libc.syscall(317, 1, 1, ctypes.byref(program)))  # SECCOMP_FILTER_FLAG_TSYNC
