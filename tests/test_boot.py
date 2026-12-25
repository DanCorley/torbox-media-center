import os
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
os.environ["MOUNT_PATH"] = os.path.join(tempfile.mkdtemp(), "mount")

from functions import appFunctions


class BootUpTest(unittest.TestCase):
    def test_no_api_key_in_log(self):
        with self.assertLogs("functions.appFunctions", level="INFO") as logs:
            appFunctions.bootUp()
        self.assertNotIn("test-key", " ".join(logs.output))

    def test_no_version_warning_when_offline(self):
        with patch.object(appFunctions, "getLatestVersion", return_value=None), \
             self.assertNoLogs(level="WARNING"):
            appFunctions.bootUp()

    def test_version_warning_on_newer_release(self):
        with patch.object(appFunctions, "getLatestVersion", return_value="v9.9.9"), \
             self.assertLogs("functions.appFunctions", level="WARNING"):
            appFunctions.bootUp()


if __name__ == "__main__":
    unittest.main()
