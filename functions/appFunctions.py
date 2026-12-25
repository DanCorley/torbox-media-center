import glob
import logging
import os

import git

from functions.databaseFunctions import clearDatabase, getAllData, insertData
from functions.torboxFunctions import DownloadType, getUserDownloads
from library.app import MOUNT_REFRESH_TIME, RAW_MODE, getCurrentVersion
from library.filesystem import MOUNT_METHOD, MOUNT_PATH
from library.torbox import TORBOX_API_KEY

logger = logging.getLogger(__name__)


def initializeFolders():
    folders = [MOUNT_PATH]
    if not RAW_MODE:
        folders.extend([
            os.path.join(MOUNT_PATH, "movies"),
            os.path.join(MOUNT_PATH, "series"),
        ])
    for folder in folders:
        os.makedirs(folder, exist_ok=True)
    # Only delete what the app creates: *.strm files and folders left empty by
    # their removal. Anything else in the mount path belongs to the user.
    for strm_file in glob.glob(os.path.join(MOUNT_PATH, "**", "*.strm"), recursive=True):
        try:
            os.remove(strm_file)
            logger.debug(f"Removed {strm_file}")
            dir = os.path.dirname(strm_file)
            while dir != MOUNT_PATH and not os.listdir(dir):
                os.rmdir(dir)
                dir = os.path.dirname(dir)
        except OSError as e:
            logger.error(f"Error removing {strm_file}: {e}")

def getAllUserDownloadsFresh():
    all_downloads = []
    logger.info("Fetching all user downloads...")
    for download_type in DownloadType:
        logger.debug(f"Fetching {download_type.value} downloads...")
        downloads, success, detail = getUserDownloads(download_type)
        if not success:
            logger.error(f"Error fetching {download_type.value}: {detail}")
            continue
        logger.debug(f"Clearing database for {download_type.value}...")
        success, detail = clearDatabase(download_type.value)
        if not success:
            logger.error(f"Error clearing {download_type.value} database: {detail}")
            continue
        if not downloads:
            logger.info(f"No {download_type.value} downloads found.")
            continue
        for download in downloads:
            stored, detail = insertData(download, download_type.value)
            if not stored:
                logger.error(f"Error storing {download_type.value} download: {detail}")
        all_downloads.extend(downloads)
        logger.debug(f"Fetched {len(downloads)} {download_type.value} downloads.")
    if MOUNT_METHOD == "strm":
        from functions.stremFilesystemFunctions import runStrm
        runStrm()
    return all_downloads

def getAllUserDownloads():
    all_downloads = []
    for download_type in DownloadType:
        logger.debug(f"Fetching {download_type.value} downloads...")
        downloads, success, detail = getAllData(download_type.value)
        if not success:
            logger.error(f"Error fetching {download_type.value}: {detail}")
            continue
        all_downloads.extend(downloads)
        logger.debug(f"Fetched {len(downloads)} {download_type.value} downloads.")
    return all_downloads

def bootUp():
    logger.debug("Booting up...")
    logger.info("Mount method: %s", MOUNT_METHOD)
    logger.info("Mount path: %s", MOUNT_PATH)
    logger.info("TorBox API Key: %s", TORBOX_API_KEY)
    logger.info("Mount refresh time: %s %s", MOUNT_REFRESH_TIME, "hours")

    # check version
    latest_version = getLatestVersion()
    current_version = getCurrentVersion()

    if latest_version != current_version:
        logger.warning(f"!!! A new version of TorBox Media Center is available: {latest_version}. You are running version: {current_version}. Please consider updating to the latest version. !!!")

    initializeFolders()

    return True

def getMountMethod():
    return MOUNT_METHOD

def getMountPath():
    return MOUNT_PATH

def getMountRefreshTime():
    return MOUNT_REFRESH_TIME

def getLatestVersion():
    try:
        url = "https://github.com/torbox-app/torbox-media-center.git"
        g = git.cmd.Git()
        tags_output = g.ls_remote("--tags", url)
        tags = [line.split("refs/tags/")[1] for line in tags_output.splitlines() if "refs/tags/" in line]
        tags = [tag for tag in tags if not tag.endswith("^{}")]
        tags.sort(key=lambda s: list(map(int, s.lstrip('v').split('.'))))
        latest_tag = tags[-1] if tags else None
        return latest_tag
    except Exception as e:  # noqa: BLE001 - git/network boundary, report and continue
        logger.error(f"Error fetching latest version: {e}")
        return None

