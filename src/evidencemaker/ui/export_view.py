"""PDF export progress and summary, shown inside the list window (FR-049 - FR-051).

The export runs in a worker thread of the UI process; the thread only fills a queue that Tk drains.
"""

import queue
import threading
import tkinter as tk
from tkinter import ttk

from ..core import imagemeta

_POLL_MS = 50


class ExportView:
    def __init__(self, host, parent, job, on_close):
        self.host, self.job, self.on_closed = host, job, on_close
        self.events: queue.Queue = queue.Queue()
        self.finished = False
        self.frame = ttk.Frame(parent, padding=(8, 8))
        self.status = ttk.Label(self.frame, text="", wraplength=host.px(520), justify="left")
        self.status.pack(anchor="w")
        self.bar = ttk.Progressbar(self.frame, mode="determinate", maximum=1000)
        self.bar.pack(fill="x", pady=6)
        self.details = tk.Text(self.frame, height=8, width=70, wrap="word")
        self.button = ttk.Button(self.frame, text=host.t("button.cancel"), command=self.cancel)
        self.button.pack(anchor="e")
        self.frame.pack(fill="x")
        self._totals: dict = {}
        host.send("export_state", state="running")
        self.thread = threading.Thread(target=self._work, name="pdf-export")
        self.thread.start()
        self._after = self.frame.after(_POLL_MS, self._poll)

    def _work(self) -> None:
        try:
            self.job.run(
                progress=lambda *step: self.events.put(("progress", step)),
                on_pdf=lambda pdf: self.events.put(("pdf", pdf)),
                on_failed=lambda folder, reason: self.events.put(("failed", (folder, reason))),
            )
        finally:
            self.events.put(("end", None))

    def _poll(self) -> None:
        self._after = None
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self._progress(*value)
            elif kind == "pdf":
                self.host.send("pdf_written", path=str(value))
            elif kind == "failed":
                self.host.send("log_error", operation="export_pdf", target=str(value[0]), cause=self.job.causes[value[0]])
            else:
                self._summary()
                return
        self._after = self.frame.after(_POLL_MS, self._poll)

    def _progress(self, index, total, folder, image) -> None:
        if folder not in self._totals:
            try:
                self._totals[folder] = max(len(imagemeta.list_pngs(folder)), 1)
            except OSError:
                self._totals[folder] = 1
        part = min(image / self._totals[folder], 1.0)
        self.bar.configure(value=1000 * (index + part) / total)
        self.status.configure(text=self.host.t("export.progress", done=index + 1, total=total, folder=folder.name))

    def _summary(self) -> None:
        self.finished = True
        job, t = self.job, self.host.t
        heading = t("export.summary", exported=len(job.done), skipped=len(job.skipped), failed=len(job.failed))
        if job.canceled:
            heading = f"{t('export.canceled')}\n{heading}"
        lines = [t("export.exported_line", folder=f.name, pdf=pdf) for f, pdf in job.done]
        lines += [t("export.skipped_line", folder=f.name, reason=t(f"export.skip_{why}")) for f, why in job.skipped]
        lines += [t("export.failed_line", folder=f.name, reason=reason) for f, reason in job.failed]
        self.status.configure(text=heading)
        self.bar.pack_forget()
        self.details.insert("1.0", "\n".join(lines))
        self.details.configure(state="disabled")
        self.details.pack(fill="x", pady=6, before=self.button)
        self.button.configure(text=t("button.close"), command=self.close, state="normal")
        self.host.send("export_state", state="summary")

    def cancel(self) -> None:
        self.job.cancel()
        self.button.configure(state="disabled")

    def close(self) -> None:
        self.frame.destroy()
        self.host.send("export_state", state="none")
        self.on_closed()

    def quit(self) -> None:
        """Quit: no summary; return only after the PDF being written has been deleted (FR-051)."""
        self.job.cancel()
        if self._after is not None:
            self.frame.after_cancel(self._after)
            self._after = None
        self.thread.join()
