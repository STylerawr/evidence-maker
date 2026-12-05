import io
import subprocess
import sys

from evidencemaker.ui.transport import InProcessTransport, PipeTransport


def test_in_process_messages_are_delivered_only_on_poll():
    first, second = InProcessTransport.pair()
    received = []
    second.on_receive(received.append)
    first.send({"type": "a"})
    assert received == []
    second.poll()
    assert received == [{"type": "a"}]


def test_pipe_lines_are_split_and_bad_lines_skipped():
    data = '{"type": "a", "x": "案件"}\nnot json\n[1]\n{"type": "b"}\n'.encode("utf-8")
    transport = PipeTransport(io.BytesIO(data), io.BytesIO())
    received = []
    transport.on_receive(received.append)
    transport.start()
    transport.join(5)
    transport.poll()
    assert received == [{"type": "a", "x": "案件"}, {"type": "b"}]
    assert transport.closed


def test_child_exits_cleanly_while_its_stdin_is_still_open():
    code = ("import sys, time\n"
            "from evidencemaker.ui.transport import PipeTransport\n"
            "t = PipeTransport(sys.stdin.buffer, sys.stdout.buffer)\n"
            "t.start(); time.sleep(0.2); t.send({'type': 'bye'})\n")
    child = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE)
    try:
        assert child.wait(10) == 0, child.stderr.read().decode()
        assert child.stdout.readline() == b'{"type": "bye"}\n'
    finally:
        child.kill()
        for stream in (child.stdin, child.stdout, child.stderr):
            stream.close()
