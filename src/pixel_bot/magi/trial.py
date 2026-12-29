"""Windows demo lifetime and isolated opt-in diagnostic history."""
import ctypes
import json
from pathlib import Path


def bind_lifetime(proc):
    """Keep a non-inherited kill-on-close Windows job for this server only."""
    from ctypes import wintypes as w
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.restype = w.HANDLE
    job = create(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on Win64, LimitFlags at byte 16.
    if ctypes.sizeof(w.HANDLE) != 8:
        kernel.CloseHandle(w.HANDLE(job))
        raise RuntimeError("Demo requires 64-bit Windows")
    info = ctypes.create_string_buffer(144)
    w.DWORD.from_buffer(info, 16).value = 0x2000
    handle = w.HANDLE(job)
    if not (kernel.SetInformationJobObject(handle, 9, info, len(info))
            and kernel.AssignProcessToJobObject(handle, w.HANDLE(int(proc._handle)))):
        error = ctypes.get_last_error()
        kernel.CloseHandle(handle)
        raise ctypes.WinError(error)
    return lambda: kernel.CloseHandle(handle)


def history(root: Path, action: str, decision=None):
    """No proposal text, generated text, identifiers or cross-session prompting."""
    file = root / "nemotron-stats.json"
    if action == "clear":
        file.unlink(missing_ok=True)
        return []
    if action not in ("save", "show"):
        return []
    rows = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
    if not isinstance(rows, list) or not all(
        type(row) is list and len(row) == 2 and row[0] in ("approve","revise","defer","escalate","reject")
        and type(row[1]) is int and 0 <= row[1] <= 6 for row in rows
    ):
        raise ValueError("Invalid history")
    if action == "save":
        rows = rows[-19:] + [[decision.status.value, decision.metadata["valid"]]]
        root.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows), encoding="utf-8")
        tmp.replace(file)
    return rows
