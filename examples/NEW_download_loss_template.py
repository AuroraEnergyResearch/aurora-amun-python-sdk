"""Step 0: download the blank Amun Loss Template to fill in, then upload it with NEW_upload_loss_file.py."""
import logging
import os

from aurora.amun.client.session import AmunSession

from NEW_full_horizon_steps import OUT_DIR, load_local_env, setup_file_and_console_loggers

log = logging.getLogger(__name__)


def main():
    load_local_env()
    setup_file_and_console_loggers("download_loss_template.log")
    session = AmunSession()
    path = session.download_loss_template(os.path.join(OUT_DIR, "Amun Loss Template.xlsx"))
    log.info(f"Saved the Amun Loss Template to '{path}'")


if __name__ == "__main__":
    main()
