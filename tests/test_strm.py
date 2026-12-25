import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

os.environ["TORBOX_API_KEY"] = "test-key"
os.environ["MOUNT_METHOD"] = "strm"
os.environ["MOUNT_REFRESH_TIME"] = "normal"
os.environ["ENABLE_METADATA"] = "false"
os.environ["RAW_MODE"] = "false"

from functions import appFunctions, stremFilesystemFunctions


class StrmMountTest(unittest.TestCase):
    def setUp(self):
        self.mount = tempfile.mkdtemp()
        patchers = [
            patch.object(appFunctions, "MOUNT_PATH", self.mount),
            patch.object(stremFilesystemFunctions, "MOUNT_PATH", self.mount),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        shutil.rmtree(self.mount, ignore_errors=True)

    def test_initialize_folders_keeps_non_strm_files(self):
        keep_dir = os.path.join(self.mount, "other")
        os.makedirs(keep_dir)
        keep_file = os.path.join(keep_dir, "keep.txt")
        with open(keep_file, "w") as f:
            f.write("keep")
        stale_dir = os.path.join(self.mount, "movies", "Old (2019)")
        os.makedirs(stale_dir)
        with open(os.path.join(stale_dir, "old.strm"), "w") as f:
            f.write("stale")

        appFunctions.initializeFolders()

        self.assertTrue(os.path.exists(keep_file))
        self.assertFalse(os.path.exists(stale_dir))

    def test_run_strm_mounts_two_copies_of_one_film(self):
        base = {
            "metadata_mediatype": "movie",
            "metadata_rootfoldername": "Title (2019)",
            "metadata_filename": "Title (2019).mkv",
            "download_link": "http://link",
        }
        downloads = [dict(base, item_id=1), dict(base, item_id=2)]
        with patch.object(stremFilesystemFunctions, "getAllUserDownloads", return_value=downloads):
            stremFilesystemFunctions.runStrm()

        folder = os.path.join(self.mount, "movies", "Title (2019)")
        self.assertTrue(os.path.exists(os.path.join(folder, "Title (2019).mkv.strm")))
        self.assertTrue(os.path.exists(os.path.join(folder, "Title (2019) (2).mkv.strm")))


if __name__ == "__main__":
    unittest.main()
