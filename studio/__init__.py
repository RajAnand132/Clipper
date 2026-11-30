"""PeakCut's code. One thing happens on import: a harmless Windows message is kept out of the log (below)."""
import sys

if sys.platform == "win32":
    # When the other side closes a connection first (the 3D browser after a scene is drawn or stopped, or a page
    # reloading), Windows' asyncio tries to shut the already-closed socket and prints a long "ConnectionResetError:
    # [WinError 10054]" traceback. Nothing has failed; only that message is skipped, every other error still shows.
    try:
        from asyncio import proactor_events as _pe

        _lost = _pe._ProactorBasePipeTransport._call_connection_lost

        def _call_connection_lost(self, exc):
            try:
                _lost(self, exc)
            except (ConnectionResetError, ConnectionAbortedError):
                pass

        _pe._ProactorBasePipeTransport._call_connection_lost = _call_connection_lost
    except Exception:  # noqa: BLE001  (a Python without it: the message just shows as before)
        pass
