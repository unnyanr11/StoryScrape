"""
MIT License

Copyright (c) 2024 Aryan Kumar Sinha

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import os
import time
import logging
from datetime import datetime
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Google Drive integration (optional – only active when credentials exist)
# ---------------------------------------------------------------------------
DRIVE_ENABLED = False
try:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.service_account import Credentials

    _SCOPES = ["https://www.googleapis.com/auth/drive.file"]
    _SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "service_account.json")
    _DRIVE_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "")  # set in env or leave empty for root

    if os.path.exists(_SERVICE_ACCOUNT_FILE):
        _creds = Credentials.from_service_account_file(_SERVICE_ACCOUNT_FILE, scopes=_SCOPES)
        _drive_service = build("drive", "v3", credentials=_creds)
        DRIVE_ENABLED = True
except ImportError:
    pass  # google-api-python-client not installed; Drive upload silently disabled

# Configure logging to save information and errors to a file
logging.basicConfig(
    filename="story_downloader.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


# ---------------------------------------------------------------------------
# Google Drive helpers
# ---------------------------------------------------------------------------

def _get_or_create_drive_folder(name: str, parent_id: str = "") -> str:
    """Return the Drive folder ID for `name`, creating it if necessary."""
    query = f"mimeType='application/vnd.google-apps.folder' and name='{name}' and trashed=false"
    if parent_id:
        query += f" and '{parent_id}' in parents"
    results = _drive_service.files().list(q=query, fields="files(id)").execute()
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    meta = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
    if parent_id:
        meta["parents"] = [parent_id]
    folder = _drive_service.files().create(body=meta, fields="id").execute()
    return folder["id"]


def upload_file_to_drive(local_path: str, filename: str, folder_id: str = "") -> None:
    """Upload `local_path` to Google Drive inside `folder_id`."""
    if not DRIVE_ENABLED:
        return
    try:
        mime = "video/mp4" if local_path.lower().endswith(".mp4") else "image/jpeg"
        meta = {"name": filename}
        if folder_id:
            meta["parents"] = [folder_id]
        media = MediaFileUpload(local_path, mimetype=mime, resumable=True)
        _drive_service.files().create(body=meta, media_body=media, fields="id").execute()
        logging.info(f"Uploaded {filename} to Drive folder {folder_id or 'root'}")
    except Exception as exc:
        logging.error(f"Drive upload failed for {filename}: {exc}")


# ---------------------------------------------------------------------------
# Core scraper
# ---------------------------------------------------------------------------

def download_stories_for_all_users(page, user_list):
    """
    Download stories for all users in the given list.

    Args:
        page (Page): The Playwright page object.
        user_list (list): List of Instagram usernames.
    """
    for user in user_list:
        get_to_download_page(page, user)


def get_to_download_page(page, username):
    """
    Navigate to the story download page for a specific user and initiate the download process.

    Args:
        page (Page): The Playwright page object.
        username (str): The Instagram username to download stories from.
    """
    igram_url = "https://igram.world/story-saver"
    page.goto(igram_url)
    page.wait_for_timeout(5000)

    page.fill("#search-form-input", username)
    page.wait_for_timeout(500)
    page.click('button.search-form__button[type="submit"]')
    page.wait_for_timeout(500)

    # Dismiss the consent / cookie modal if it appears
    try:
        page.click('button.modal__btn[data-micromodal-close]', timeout=4000)
    except Exception:
        pass  # modal may not always appear

    page.wait_for_timeout(5000)

    # Switch to the "stories" tab
    try:
        page.click(
            'ul.tabs-component li.tabs-component__item:has(button:has-text("stories")) button.tabs-component__button',
            timeout=6000,
        )
    except Exception:
        logging.warning(f"Could not click stories tab for user {username} – skipping.")
        return

    download_stories(page, username)


def download_stories(page, username):
    """
    Download all available stories for a given user.

    Args:
        page (Page): The Playwright page object.
        username (str): The Instagram username of the story owner.
    """
    try:
        page.wait_for_selector("a.button.button--filled.button__download", timeout=10000)
        download_buttons = page.query_selector_all("a.button.button--filled.button__download")

        # Local directory: YYYY-MM-DD/username/
        today = datetime.now().strftime("%Y-%m-%d")
        user_dir = os.path.join(today, username)
        os.makedirs(user_dir, exist_ok=True)

        # Prepare Drive folders if enabled
        if DRIVE_ENABLED:
            root_folder_id = _DRIVE_FOLDER_ID or ""
            date_folder_id = _get_or_create_drive_folder(today, root_folder_id)
            user_folder_id = _get_or_create_drive_folder(username, date_folder_id)
        else:
            user_folder_id = ""

        for i, button in enumerate(download_buttons, start=1):
            with page.expect_download() as download_info:
                button.click()
                # Some versions show a modal after clicking; dismiss if present
                try:
                    page.wait_for_selector('button.modal__btn[data-micromodal-close]', timeout=3000)
                    page.click('button.modal__btn[data-micromodal-close]')
                except Exception:
                    pass

            page.wait_for_timeout(1000)
            download = download_info.value

            local_path = os.path.join(user_dir, f"{i}_{download.suggested_filename}")
            download.save_as(local_path)
            logging.info(f"Saved story {i} for @{username} → {local_path}")

            # Upload to Drive
            if DRIVE_ENABLED:
                upload_file_to_drive(
                    local_path,
                    f"{i}_{download.suggested_filename}",
                    user_folder_id,
                )

    except Exception as e:
        logging.error(f"An error occurred while downloading stories for user {username}: {e}")


def main(usernames_list, interval_hours):
    """
    Main function to run the story downloader at specified intervals.

    Args:
        usernames_list (list): List of Instagram usernames to download stories from.
        interval_hours (int): Number of hours to wait between sessions. 0 = run once.
    """
    while True:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)  # change to headless=True for background use
            page = browser.new_page()

            logging.info("Starting scheduled download...")
            download_stories_for_all_users(page, usernames_list)
            browser.close()
            logging.info(
                f"Download complete. Waiting for next interval ({interval_hours} hours)..."
            )

        if interval_hours == 0:
            break

        time.sleep(interval_hours * 3600)


if __name__ == "__main__":
    # Quick test without the GUI
    with open("usernames.txt", "r") as f:
        usernames_list = [line.strip() for line in f if line.strip()]

    main(usernames_list, 0)
