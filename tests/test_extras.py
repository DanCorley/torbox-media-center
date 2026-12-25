import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

os.environ["TORBOX_API_KEY"] = "test-key"
os.environ["MOUNT_METHOD"] = "strm"
os.environ["ENABLE_METADATA"] = "false"
os.environ["RAW_MODE"] = "false"

import PTN

from functions.torboxFunctions import getSkipReason

# (file name, torrent name, skipped)
CASES = [
    ("Interview.2007.1080p.BluRay.x264-GROUP.mkv", "Interview.2007.1080p.BluRay.x264-GROUP", False),
    ("Trailer Park Boys The Movie 2006 1080p.mkv", "Trailer Park Boys The Movie 2006 1080p", False),
    ("Jungle.2017.1080p.WEB-DL.mkv", "Jungle.2017.1080p.WEB-DL", False),
    ("Interview - Greg McLean.mkv", "Jungle.2017.1080p.WEB-DL", True),
    ("Jungle.2017.Interview.Greg.McLean.1080p.mkv", "Jungle.2017.1080p.WEB-DL", True),
]


class ExtrasFilterTest(unittest.TestCase):
    def test_extras_filter(self):
        for file_name, item_name, skipped in CASES:
            item = {"name": item_name}
            file = {"short_name": file_name, "mimetype": "video/x-matroska"}
            reason = getSkipReason(item, file, PTN.parse(file_name))
            self.assertEqual(reason is not None, skipped, file_name)


if __name__ == "__main__":
    unittest.main()
