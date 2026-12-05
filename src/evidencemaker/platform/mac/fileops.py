"""No-overwrite rename and publish on Mac (research R11)."""

import ctypes
import os
from pathlib import Path

_RENAME_EXCL = 0x00000004


class MacFileOps:
    def rename_noreplace(self, src: Path, dst: Path) -> None:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        if libc.renamex_np(os.fsencode(src), os.fsencode(dst), _RENAME_EXCL) != 0:
            number = ctypes.get_errno()
            raise OSError(number, os.strerror(number), str(src), None, str(dst))  # EEXIST -> FileExistsError

    def publish_noreplace(self, tmp: Path, final: Path) -> None:
        try:
            os.link(tmp, final)
        except FileExistsError:
            raise
        except OSError:  # the volume has no hard links
            self.rename_noreplace(tmp, final)
            return
        try:
            os.unlink(tmp)
        except OSError:
            os.unlink(final)  # either fully happens or not at all
            raise
