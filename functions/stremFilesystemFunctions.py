import glob
import logging
import os
from datetime import datetime

from functions.appFunctions import getAllUserDownloads
from library.app import RAW_MODE
from library.filesystem import MOUNT_PATH

logger = logging.getLogger(__name__)


def generateFolderPath(data: dict) -> str | None:
    """
    Takes in a user download and returns the folder path for the download.
    """
    
    if RAW_MODE:
        original_path = data.get("path")
        if original_path:
            return os.path.dirname(original_path)
        return None
    else:
      root_folder: str | None = data.get("metadata_rootfoldername", None)
      metadata_foldername: str | None = data.get("metadata_foldername", None)

      if not root_folder:
          return None

      if data.get("metadata_mediatype") == "series":
          if not metadata_foldername:
              return None
          folder_path = os.path.join(
              root_folder,
              metadata_foldername,
          )
      elif data.get("metadata_mediatype") == "movie":
          folder_path = os.path.join(
              root_folder
          )

      elif data.get("metadata_mediatype") == "anime":
          if not metadata_foldername:
              return None
          folder_path = os.path.join(
              root_folder,
              metadata_foldername,
          )
          
      return folder_path

def generateStremFile(file_path: str, url: str, type: str, file_name: str, download=None):
    if RAW_MODE:
        original_path = download.get("path")
        if original_path:
            full_path = os.path.join(MOUNT_PATH, os.path.dirname(original_path))
    else:
        if type == "movie":
            type = "movies"
        elif type == "series" or type == "anime":
            type = "series"
        full_path = os.path.join(MOUNT_PATH, type, file_path)
    try:
        os.makedirs(full_path, exist_ok=True)
        strm_file_path = f"{full_path}/{file_name}.strm"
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
        file_path = generateFolderPath(download)
        if file_path is None:
            continue
        file_name = download.get("metadata_filename")
        if RAW_MODE:
            folder = os.path.join(MOUNT_PATH, file_path)
        else:
            type = download.get("metadata_mediatype")
            if type == "movie":
                type = "movies"
            elif type == "series" or type == "anime":
                type = "series"
            folder = os.path.join(MOUNT_PATH, type, file_path)
        strm_path = os.path.join(folder, f"{file_name}.strm")
        if strm_path in new_strm_files:
            # Two copies of one film share a title/year; keep both, distinguished by item id.
            base, ext = os.path.splitext(file_name)
            file_name = f"{base} ({download.get('item_id')}){ext}"
            strm_path = os.path.join(folder, f"{file_name}.strm")
        new_strm_files.add(strm_path)
        generateStremFile(file_path, download.get("download_link"), download.get("metadata_mediatype"), file_name, download)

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
    folders = [
        MOUNT_PATH,
        os.path.join(MOUNT_PATH, "movies"),
        os.path.join(MOUNT_PATH, "series"),
    ]
    for folder in folders:
        if os.path.exists(folder):
            logger.debug(f"Folder {folder} already exists. Deleting...")
            for item in os.listdir(folder):
                item_path = os.path.join(folder, item)
                if os.path.isdir(item_path):
                    import shutil
                    shutil.rmtree(item_path)
                else:
                    os.remove(item_path)
