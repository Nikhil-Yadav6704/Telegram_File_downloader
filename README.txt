TELEGRAM VIDEO DOWNLOADER
=========================

SETUP FOR NEW USERS:
1. Double-click "setup.bat" (Windows) or run "python setup.py"
2. Wait for installation to complete
3. Double-click "run.bat" to start downloading

MANUAL SETUP:
1. Install Python 3.7+ from https://python.org
2. Install dependencies: pip install -r requirements.txt
3. Install speed booster: pip install cryptg
4. Double-click "run.bat" to start

USAGE:
1. Run the program (double-click run.bat)
2. Choose download mode (batch or single)
3. Paste your Telegram link
4. Select files to download (if batch mode)

SPEED TIPS:
- The cryptg package provides 10-50x faster downloads
- Edit speed_config.py to adjust concurrent downloads
- Close other internet-heavy programs while downloading

SUPPORTED LINKS:
- Group messages: https://t.me/c/1234567890/123
- Topic messages: https://t.me/c/1234567890/456/123

FILES:
- setup.bat / setup.py = Install dependencies (run once)
- run.bat = Start the downloader
- telegram3.py = Main program
- speed_config.py = Speed settings
- requirements.txt = Required packages