import os
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

_WORKDIR = tempfile.mkdtemp()
os.environ["TORBOX_API_KEY"] = "test-key"
os.environ["MOUNT_METHOD"] = "strm"
os.environ["MOUNT_REFRESH_TIME"] = "normal"
os.environ["ENABLE_METADATA"] = "false"
os.environ["RAW_MODE"] = "false"
os.environ["MOUNT_PATH"] = os.path.join(_WORKDIR, "mount")

from functions import appFunctions  # noqa: E402
from functions import databaseFunctions  # noqa: E402
from functions import stremFilesystemFunctions  # noqa: E402


def _downloads(torrents):
    def fetch(download_type):
        if download_type is appFunctions.DownloadType.torrent:
            return torrents, True, "ok"
        return [], True, "none"

    return fetch


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self._old_cwd = os.getcwd()
        os.chdir(_WORKDIR)
        databaseFunctions.closeAllDatabases()
        for name in ("torrents", "usenet", "webdl"):
            databaseFunctions.clearDatabase(name)

    def tearDown(self):
        databaseFunctions.closeAllDatabases()
        os.chdir(self._old_cwd)

    def test_failed_fetch_keeps_existing_rows(self):
        with patch.object(appFunctions, "getUserDownloads", side_effect=_downloads([{"file_name": "a.mkv"}])):
            appFunctions.getAllUserDownloadsFresh()
        with patch.object(appFunctions, "getUserDownloads", side_effect=lambda t: (None, False, "boom") if t is appFunctions.DownloadType.torrent else ([], True, "none")):
            appFunctions.getAllUserDownloadsFresh()

        rows, success, _ = databaseFunctions.getAllData("torrents")
        self.assertTrue(success)
        self.assertEqual(rows, [{"file_name": "a.mkv"}])

    def test_success_replaces_existing_rows(self):
        with patch.object(appFunctions, "getUserDownloads", side_effect=_downloads([{"file_name": "a.mkv"}])):
            appFunctions.getAllUserDownloadsFresh()
        with patch.object(appFunctions, "getUserDownloads", side_effect=_downloads([{"file_name": "b.mkv"}])):
            appFunctions.getAllUserDownloadsFresh()

        rows, success, _ = databaseFunctions.getAllData("torrents")
        self.assertTrue(success)
        self.assertEqual(rows, [{"file_name": "b.mkv"}])

    def test_refresh_strm_refreshes_then_runs_strm(self):
        calls = []
        with patch.object(stremFilesystemFunctions, "getAllUserDownloadsFresh", side_effect=lambda: calls.append("fetch")), \
             patch.object(stremFilesystemFunctions, "runStrm", side_effect=lambda: calls.append("strm")):
            stremFilesystemFunctions.refreshStrm()

        self.assertEqual(calls, ["fetch", "strm"])


if __name__ == "__main__":
    unittest.main()
