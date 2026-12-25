import logging
import sys

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.blocking import BlockingScheduler

from functions.appFunctions import bootUp, getAllUserDownloadsFresh
from functions.databaseFunctions import closeAllDatabases
from library.app import MOUNT_REFRESH_TIME
from library.filesystem import MOUNT_METHOD

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s,%(msecs)03d %(name)s %(levelname)s %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logging.getLogger("httpx").setLevel(logging.WARNING)

if __name__ == "__main__":
    bootUp()
    mount_method = MOUNT_METHOD

    if mount_method == "strm":
        scheduler = BlockingScheduler()
    elif mount_method == "fuse":
        if sys.platform == "win32":
            logger.error("The FUSE mount method is not supported on Windows. Please use the STRM mount method or run this application on a Linux system.")
            sys.exit(1)
        scheduler = BackgroundScheduler()
    else:
        logger.error("Invalid mount method specified.")
        sys.exit(1)

    user_downloads = getAllUserDownloadsFresh()

    scheduler.add_job(
        getAllUserDownloadsFresh,
        "interval",
        hours=MOUNT_REFRESH_TIME,
        id="get_all_user_downloads_fresh",
    )

    try:
        logger.info("Starting scheduler and mounting...")
        if mount_method == "strm":
            scheduler.start()
        elif mount_method == "fuse":
            from functions.fuseFilesystemFunctions import runFuse
            scheduler.start()
            runFuse()
    except (KeyboardInterrupt, SystemExit):
        if mount_method == "fuse":
            from functions.fuseFilesystemFunctions import unmountFuse
            unmountFuse()
        elif mount_method == "strm":
            from functions.strmFilesystemFunctions import unmountStrm
            unmountStrm()
        closeAllDatabases()
        sys.exit(0)