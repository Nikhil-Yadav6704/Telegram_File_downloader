# TELEGRAM DOWNLOADER - SPEED CONFIGURATION
# Modify these settings to optimize download speed for your connection

# ===========================================
# BASIC SETTINGS
# ===========================================
API_ID = '9513638'  # Your API ID from https://my.telegram.org/apps
API_HASH = 'a318e3ebc4847a7625b9b69571125cff'  # Your API Hash
DOWNLOAD_PATH = './OS/'

# ===========================================
# FILENAME SETTINGS
# ===========================================
USE_CAPTION_AS_FILENAME = True     # True = use caption, False = use original filename

# ===========================================
# SPEED SETTINGS - OPTIMIZED FOR HIGH BANDWIDTH
# ===========================================
MAX_CONCURRENT_DOWNLOADS = 10      # Number of simultaneous downloads
CONNECTION_RETRIES = 3             # Connection retry attempts
DOWNLOAD_TIMEOUT = 30              # Timeout per chunk (seconds)
USE_IPV6 = False                   # Use IPv6 (True/False)
FLOOD_SLEEP_THRESHOLD = 30         # Rate limit wait time
REQUEST_RETRIES = 3                # Request retry attempts  
RETRY_DELAY = 0.2                  # Delay between retries (seconds)

# ===========================================
# ADAPTIVE CHUNK SIZES FOR HIGH-SPEED CONNECTIONS
# ===========================================
# These settings control chunk sizes based on file size (much better than fixed size)

# Conservative chunk sizes (AGGRESSIVE_DOWNLOAD = False)
CONSERVATIVE_SMALL_FILES_MB = 1     # Files < 10MB
CONSERVATIVE_MEDIUM_FILES_MB = 2    # Files 10-100MB  
CONSERVATIVE_LARGE_FILES_MB = 4     # Files 100-500MB
CONSERVATIVE_HUGE_FILES_MB = 8      # Files > 500MB

# Aggressive chunk sizes (AGGRESSIVE_DOWNLOAD = True) - CURRENT ACTIVE
AGGRESSIVE_SMALL_FILES_MB = 1       # Files < 50MB
AGGRESSIVE_MEDIUM_FILES_MB = 4      # Files 50-200MB  
AGGRESSIVE_LARGE_FILES_MB = 8      # Files 200-500MB
AGGRESSIVE_HUGE_FILES_MB = 16       # Files > 500MB

# High-speed optimizations
AGGRESSIVE_DOWNLOAD = True         # Use aggressive chunk sizes above
LARGE_BUFFER_SIZE = True          # Use larger network buffers

# Parallel chunk download for large files
PARALLEL_CHUNK_DOWNLOAD = False    # Set to True to enable (may cause corruption), False for reliable downloads

print(f"Speed Config Loaded:")
print(f"- Concurrent Downloads: {MAX_CONCURRENT_DOWNLOADS}")
if AGGRESSIVE_DOWNLOAD:
    print(f"- Chunk Sizes: {AGGRESSIVE_SMALL_FILES_MB}MB/{AGGRESSIVE_MEDIUM_FILES_MB}MB/{AGGRESSIVE_LARGE_FILES_MB}MB/{AGGRESSIVE_HUGE_FILES_MB}MB (Aggressive)")
else:
    print(f"- Chunk Sizes: {CONSERVATIVE_SMALL_FILES_MB}MB/{CONSERVATIVE_MEDIUM_FILES_MB}MB/{CONSERVATIVE_LARGE_FILES_MB}MB/{CONSERVATIVE_HUGE_FILES_MB}MB (Conservative)")
print(f"- Connection Retries: {CONNECTION_RETRIES}")
print(f"- Aggressive Mode: {AGGRESSIVE_DOWNLOAD}")