"""Windows spooler logic against a mocked winspool.drv.

Runs on ANY OS: ``printer_connection._winspool`` is replaced with a fake
recording every call. Verifies the required call order, the exact release
sequence (EndPagePrinter → EndDocPrinter → ClosePrinter) on every failure
path, and that success is never announced when the transfer is incomplete.
"""
from __future__ import annotations

import ctypes

import pytest

from fastro_pos.errors import PrinterError, PrinterUnavailableError
from fastro_pos.printing import printer_connection as pc


class FakeWinspool:
    """In-memory winspool.drv: configurable failures + full call log."""

    def __init__(
        self,
        *,
        open_ok: int = 1,
        doc_ok: int = 1,
        page_ok: int = 1,
        write_ok: int = 1,
        written: int | None = None,  # None → reports full length
        end_page_ok: int = 1,
        end_doc_ok: int = 1,
        close_ok: int = 1,
    ) -> None:
        self.calls: list[str] = []
        self.doc_name: str | None = None
        self.datatype: str | None = None
        self.payload: bytes | None = None
        self._flags = {
            "Open": open_ok, "Doc": doc_ok, "Page": page_ok, "Write": write_ok,
            "EndPage": end_page_ok, "EndDoc": end_doc_ok, "Close": close_ok,
        }
        self._written = written

    def OpenPrinterW(self, name, ref, _null):
        self.calls.append("Open")
        self.printer_name = getattr(name, "value", name)
        ref._obj.value = 4242
        return self._flags["Open"]

    def StartDocPrinterW(self, _handle, _level, doc_ref):
        self.calls.append("Doc")
        doc = doc_ref._obj
        self.doc_name = doc.pDocName
        self.datatype = doc.pDatatype
        return self._flags["Doc"]  # non-zero job id on success

    def StartPagePrinter(self, _handle):  # no W variant in real winspool.drv
        self.calls.append("Page")
        return self._flags["Page"]

    def WritePrinter(self, _handle, buffer, length, written_ref):
        self.calls.append("Write")
        self.payload = ctypes.string_at(buffer, length)
        reported = self._written if self._written is not None else length
        written_ref._obj.value = reported
        self.written_reported = reported
        return self._flags["Write"]

    def EndPagePrinter(self, _handle):
        self.calls.append("EndPage")
        return self._flags["EndPage"]

    def EndDocPrinter(self, _handle):
        self.calls.append("EndDoc")
        return self._flags["EndDoc"]

    def ClosePrinter(self, _handle):
        self.calls.append("Close")
        return self._flags["Close"]


DATA = b"\x1b\x40GS-v-0-payload"


@pytest.fixture()
def fake(monkeypatch):
    fake = FakeWinspool()
    monkeypatch.setattr(pc, "_winspool", fake)
    return fake


def test_success_full_sequence(fake):
    pc.WindowsSpoolerConnection("Axiom RP80250US").send(DATA)
    assert fake.calls == ["Open", "Doc", "Page", "Write", "EndPage", "EndDoc", "Close"]
    assert fake.printer_name == "Axiom RP80250US"
    assert fake.doc_name == "FastRO POS — فاکتور"
    assert fake.datatype == "RAW"
    assert fake.payload == DATA


def test_open_failure_no_other_resources_touched(fake):
    fake._flags["Open"] = 0
    with pytest.raises(PrinterUnavailableError) as excinfo:
        pc.WindowsSpoolerConnection("بدون اتصال").send(DATA)
    assert fake.calls == ["Open"]  # nothing else opened → nothing to release
    assert "بدون اتصال" in str(excinfo.value)


def test_doc_failure_closes_printer_without_end_doc(fake):
    fake._flags["Doc"] = 0
    with pytest.raises(PrinterError):
        pc.WindowsSpoolerConnection("P").send(DATA)
    assert fake.calls == ["Open", "Doc", "Close"]  # no Page/EndPage/EndDoc


def test_page_failure_ends_doc_then_closes(fake):
    fake._flags["Page"] = 0
    with pytest.raises(PrinterError):
        pc.WindowsSpoolerConnection("P").send(DATA)
    # doc started → must be ended; page never started → no EndPage
    assert fake.calls == ["Open", "Doc", "Page", "EndDoc", "Close"]


def test_write_failure_releases_everything(fake):
    fake._flags["Write"] = 0
    with pytest.raises(PrinterError):
        pc.WindowsSpoolerConnection("P").send(DATA)
    assert fake.calls == ["Open", "Doc", "Page", "Write", "EndPage", "EndDoc", "Close"]


def test_partial_write_is_a_failure(fake):
    fake._written = len(DATA) - 7
    with pytest.raises(PrinterError) as excinfo:
        pc.WindowsSpoolerConnection("P").send(DATA)
    assert "بایت" in str(excinfo.value)  # explains the shortfall
    assert fake.calls == ["Open", "Doc", "Page", "Write", "EndPage", "EndDoc", "Close"]
    assert fake.payload == DATA


def test_end_failures_never_mask_success(fake):
    """Best-effort release: failed End*/Close do not raise after a good write."""
    fake._flags["EndPage"] = 0
    fake._flags["EndDoc"] = 0
    fake._flags["Close"] = 0
    pc.WindowsSpoolerConnection("P").send(DATA)  # must NOT raise
    assert fake.calls == ["Open", "Doc", "Page", "Write", "EndPage", "EndDoc", "Close"]


def test_zero_byte_stream_still_writes(fake):
    pc.WindowsSpoolerConnection("P").send(b"")
    assert fake.calls == ["Open", "Doc", "Page", "Write", "EndPage", "EndDoc", "Close"]
    assert fake.written_reported == 0


def test_non_windows_without_fake_raises(monkeypatch):
    monkeypatch.setattr(pc, "_winspool", None)
    with pytest.raises(PrinterUnavailableError):
        pc.WindowsSpoolerConnection("P").send(DATA)


def test_list_printers_parses_enum(monkeypatch):
    """EnumPrintersW round-trip: name pointers inside the buffer, as the real API lays them out."""
    names = ["Axiom RP80250US", "Generic / Text Only"]
    struct_size = ctypes.sizeof(pc.PRINTER_INFO_4W)
    # wchar_t is 2 bytes (UTF-16) on Windows but 4 bytes (UTF-32) on Linux —
    # the fake writes strings in the platform's native wchar encoding.
    wchar_bytes = ctypes.sizeof(ctypes.c_wchar)
    wchar_codec = "utf-16-le" if wchar_bytes == 2 else "utf-32-le"

    def wide(name: str) -> bytes:
        return name.encode(wchar_codec) + b"\x00" * wchar_bytes

    class TwoPhase:
        def __init__(self) -> None:
            self.calls = 0

        def EnumPrintersW(self, _flags, _name, _level, buffer, _bufsize, needed_ref, count_ref):
            self.calls += 1
            if self.calls == 1:  # size probe
                needed = struct_size * len(names)
                needed += sum(len(wide(n)) for n in names)
                needed_ref._obj.value = needed
                return 1
            # second call: fill the buffer — structs first, strings after them
            base = ctypes.addressof(buffer)
            addresses = []
            cursor = base + struct_size * len(names)
            for name in names:
                raw = wide(name)
                ctypes.memmove(cursor, raw, len(raw))
                addresses.append(cursor)
                cursor += len(raw)
            # cast to an ARRAY (not pointer) so element writes land in the buffer
            entries = ctypes.cast(
                buffer, ctypes.POINTER(pc.PRINTER_INFO_4W * len(names))
            ).contents
            for index, address in enumerate(addresses):
                entries[index].pPrinterName = ctypes.c_wchar_p(address)
            count_ref._obj.value = len(names)
            return 1

    monkeypatch.setattr(pc, "_winspool", TwoPhase())
    assert pc.list_windows_printers() == names
