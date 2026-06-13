# StoryScrape – Setup & Google Drive Integration

## 1. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

## 2. Run the app (GUI mode)

```bash
python frontend.py
```
Then open http://127.0.0.1:5000 in your browser.

## 3. Google Drive Integration (optional)

### Step-by-step

1. **Create a Google Cloud project** → go to https://console.cloud.google.com/
2. Enable the **Google Drive API** for the project.
3. Create a **Service Account**: IAM & Admin → Service Accounts → Create → grant *Editor* role.
4. Create a JSON key for the service account and download it. Save it as `service_account.json` **in the StoryScrape root folder** (same folder as `backend.py`).
5. In **Google Drive**, create a folder where you want stories saved. Open the folder and copy the folder ID from the URL:
   ```
   https://drive.google.com/drive/folders/<FOLDER_ID_HERE>
   ```
6. **Share that Drive folder** with the service-account email (it looks like `name@project-id.iam.gserviceaccount.com`). Give it **Editor** access.
7. Set the environment variable before running:
   ```bash
   # Windows PowerShell
   $env:GOOGLE_DRIVE_FOLDER_ID = "<your_folder_id>"
   # Linux / macOS
   export GOOGLE_DRIVE_FOLDER_ID="<your_folder_id>"
   ```
8. Run the app normally. Each downloaded story is **also uploaded** to Drive under:
   ```
   <your_folder>/YYYY-MM-DD/<username>/1_story.mp4
   ```

### Using a custom credentials path

```bash
export GOOGLE_SERVICE_ACCOUNT_JSON="/path/to/my_credentials.json"
```

### Drive disabled?

If `service_account.json` is missing or `google-api-python-client` is not installed, stories are **only saved locally** – no crash, no error. Drive upload is silently skipped.

## 4. usernames.txt format (for CLI / `__main__` mode)

One username per line:
```
natgeo
bbc
```
