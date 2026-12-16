"""Download one of your uploaded loss files (.xlsx), exactly as it was uploaded.

Find the id with NEW_list_loss_files.py. Deleted loss files can still be downloaded by id.
"""
import logging
import os
import re

from aurora.amun.client.session import AmunSession

from NEW_full_horizon_steps import OUT_DIR, load_local_env, setup_file_and_console_loggers

log = logging.getLogger(__name__)

# --- EDIT ME -----------------------------------------------------------------
LOSS_FILE_ID = "c4cc5547-ad97-42b3-9ce8-5722bf8db99a"
# -----------------------------------------------------------------------------


def output_file_name(session, loss_file_id):
    """Names the download after the loss file, or its id if it is no longer listed (deleted)."""
    names = {loss_file["id"]: loss_file["name"] for loss_file in session.get_loss_files()}
    name = re.sub(r'[<>:"/\\|?*]', "_", names.get(loss_file_id, loss_file_id))
    return name if name.lower().endswith(".xlsx") else f"{name}.xlsx"


def main():
    load_local_env()
    setup_file_and_console_loggers("download_loss_file.log")
    session = AmunSession()
    save_to = os.path.join(OUT_DIR, "loss_files", output_file_name(session, LOSS_FILE_ID))
    path = session.download_loss_file(LOSS_FILE_ID, save_to)
    log.info(f"Saved loss file {LOSS_FILE_ID} to '{path}'")


if __name__ == "__main__":
    main()
