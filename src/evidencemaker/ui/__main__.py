"""Mac UI child process: ``python -m evidencemaker.ui --ipc``."""

import sys


def main(argv=None) -> int:
    if "--ipc" not in (sys.argv[1:] if argv is None else argv):
        print("usage: python -m evidencemaker.ui --ipc", file=sys.stderr)
        return 2
    from ..platform.mac.fileops import MacFileOps
    from .host import UIHost
    from .transport import PipeTransport

    transport = PipeTransport(sys.stdin.buffer, sys.stdout.buffer)
    sys.stdout = sys.stderr  # stdout carries the protocol only
    host = UIHost(transport, MacFileOps(), exit_when_idle=True)
    transport.start()
    host.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
