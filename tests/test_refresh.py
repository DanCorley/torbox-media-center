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
        patcher = patch.object(stremFilesystemFunctions, "runStrm")
        self.run_strm = patcher.start()
        self.addCleanup(patcher.stop)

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

    def test_refresh_runs_strm_after_fetch_in_strm_mode(self):
        calls = []

        def fetch(_download_type):
            calls.append("fetch")
            return [], True, "none"

        self.run_strm.side_effect = lambda: calls.append("strm")
        with patch.object(appFunctions, "getUserDownloads", side_effect=fetch):
            appFunctions.getAllUserDownloadsFresh()

        self.assertEqual(calls[-1], "strm")
        self.assertTrue(all(call == "fetch" for call in calls[:-1]))

    def test_refresh_skips_strm_in_fuse_mode(self):
        with patch.object(appFunctions, "MOUNT_METHOD", "fuse"), \
             patch.object(appFunctions, "getUserDownloads", side_effect=_downloads([])):
            appFunctions.getAllUserDownloadsFresh()

        self.run_strm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
