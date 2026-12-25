import glob
import logging
import os
from datetime import datetime

from functions.appFunctions import getAllUserDownloads, initializeFolders
from library.app import RAW_MODE
from library.filesystem import MOUNT_PATH

logger = logging.getLogger(__name__)


def getStrmLocation(download: dict) -> tuple[str, str] | None:
    """
    Takes in a user download and returns the folder path and .strm file name
    for the download, or None when the download has no usable location.
    """

    if RAW_MODE:
        original_path = download.get("path")
        if not original_path:
            return None
        return os.path.join(MOUNT_PATH, os.path.dirname(original_path)), download.get("metadata_filename")

    root_folder: str | None = download.get("metadata_rootfoldername", None)
    if not root_folder:
        return None

    folder = root_folder
    metadata_foldername: str | None = download.get("metadata_foldername", None)
    if download.get("metadata_mediatype") in ("series", "anime"):
        if not metadata_foldername:
            return None
        folder = os.path.join(root_folder, metadata_foldername)

    type = download.get("metadata_mediatype")
    if type == "movie":
        type = "movies"
    elif type == "series" or type == "anime":
        type = "series"
    return os.path.join(MOUNT_PATH, type, folder), download.get("metadata_filename")

def writeStrmFile(folder: str, file_name: str, url: str, download=None):
    try:
        os.makedirs(folder, exist_ok=True)
        strm_file_path = f"{folder}/{file_name}.strm"
        # Skip the write when the content would not change. Rewriting every
        # .strm file on each scheduled run generates filesystem events, which
        # makes Jellyfin rescan the entire library every 5 minutes.
        try:
            with open(strm_file_path, "r", encoding="utf-8") as existing:
                if existing.read() == url:
                    return True
        except (FileNotFoundError, OSError):
            pass
        with open(strm_file_path, "w", encoding="utf-8") as file:
            file.write(url)
        if download:
            created_at = download.get("created_at")
            if created_at:
                try:
                    ts = datetime.fromisoformat(created_at.replace("Z", "+00:00")).timestamp()  # noqa: FURB162 - Python 3.10 compat
                    os.utime(strm_file_path, (ts, ts))
                except (ValueError, AttributeError, OSError):
                    pass  # fall back to current time set by the OS
        logger.debug(f"Created strm file: {strm_file_path}")
        return True
    except FileNotFoundError as e:
        logger.error(f"Error creating strm file (likely bad naming scheme of file): {e}")
        return False
    except OSError as e:
        logger.error(f"Error creating strm file (likely bad or missing permissions): {e}")
        return False
    except Exception as e:  # noqa: BLE001 - unexpected filesystem failure, return False
        logger.error(f"Error creating strm file: {e}")
        return False

def runStrm():
    all_downloads = getAllUserDownloads()
    # Get all existing .strm files
    existing_strm_files = set(glob.glob(os.path.join(MOUNT_PATH, "**", "*.strm"), recursive=True))

    new_strm_files = set()
    for download in all_downloads:
        location = getStrmLocation(download)
        if location is None:
            continue
        folder, file_name = location
        strm_path = os.path.join(folder, f"{file_name}.strm")
        if strm_path in new_strm_files:
            # Two copies of one film share a title/year; keep both, distinguished by item id.
            base, ext = os.path.splitext(file_name)
            file_name = f"{base} ({download.get('item_id')}){ext}"
            strm_path = os.path.join(folder, f"{file_name}.strm")
        new_strm_files.add(strm_path)
        writeStrmFile(folder, file_name, download.get("download_link"), download)

    # Remove .strm files for deleted downloads
    for strm_file in existing_strm_files:
        if strm_file not in new_strm_files:
            try:
                os.remove(strm_file)
                logger.debug(f"Removed stale .strm file: {strm_file}")
                # Remove empty directories
                dir = os.path.dirname(strm_file)
                while dir != MOUNT_PATH and not os.listdir(dir):
                    os.rmdir(dir)
                    dir = os.path.dirname(dir)
            except OSError as e:
                logger.error(f"Error removing .strm file: {e}")

    logger.debug(f"Updated {len(all_downloads)} strm files.")

def unmountStrm():
    """
    Deletes all strm files and any subfolders in the mount path for cleaning up.
    """
    initializeFolders()
