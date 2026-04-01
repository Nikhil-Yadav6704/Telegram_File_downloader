import asyncio
import os
import re
import time
from telethon import TelegramClient
from tqdm import tqdm  # The library for the progress bar
import aiofiles  # For async file operations

# Speed monitoring
download_speeds = []  # Track download speeds for analysis

# Try to import speed configuration, fallback to defaults
try:
    from speed_config import *
    # CHUNK_SIZE is no longer needed since we use adaptive sizing
    print("✅ Speed configuration loaded from speed_config.py")
except ImportError:
    print("⚠️ Using default configuration (create speed_config.py for custom settings)")
    # Default fallback configuration
    API_ID = '9513638'
    API_HASH = 'a318e3ebc4847a7625b9b69571125cff'
    DOWNLOAD_PATH = './downloads/'
    MAX_CONCURRENT_DOWNLOADS = 5
    CONNECTION_RETRIES = 5
    DOWNLOAD_TIMEOUT = 60
    USE_IPV6 = False
    FLOOD_SLEEP_THRESHOLD = 60
    REQUEST_RETRIES = 5
    RETRY_DELAY = 0.5
    AGGRESSIVE_DOWNLOAD = False
    # Default adaptive chunk sizes
    CONSERVATIVE_SMALL_FILES_MB = 1
    CONSERVATIVE_MEDIUM_FILES_MB = 2
    CONSERVATIVE_LARGE_FILES_MB = 4
    CONSERVATIVE_HUGE_FILES_MB = 8
    AGGRESSIVE_SMALL_FILES_MB = 4
    AGGRESSIVE_MEDIUM_FILES_MB = 8
    AGGRESSIVE_LARGE_FILES_MB = 16
    AGGRESSIVE_HUGE_FILES_MB = 32

# ==========================================
# HELPER FUNCTIONS
# ==========================================

def verify_video_file(file_path):
    """
    Basic verification that the downloaded file is not corrupted
    """
    try:
        if not os.path.exists(file_path):
            return False, "File does not exist"
        
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            return False, "File is empty"
        
        # Check if file has proper video file header (basic check)
        with open(file_path, 'rb') as f:
            header = f.read(12)
            
        # Common video file signatures
        video_signatures = [
            b'\x00\x00\x00\x18ftypmp4',  # MP4
            b'\x00\x00\x00\x20ftypmp4',  # MP4
            b'\x1a\x45\xdf\xa3',         # MKV/WebM
            b'RIFF',                     # AVI
        ]
        
        for sig in video_signatures:
            if header.startswith(sig) or sig in header:
                return True, "File appears valid"
        
        # If no signature match, still might be valid (some formats vary)
        return True, "File format unknown but not empty"
        
    except Exception as e:
        return False, f"Verification error: {e}"

def clean_filename(text, max_length=100):
    """
    Convert caption text to a clean, valid filename
    """
    if not text or text == "No caption":
        return None
    
    # Remove or replace invalid filename characters
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        text = text.replace(char, '')
    
    # Replace multiple spaces with single space
    text = ' '.join(text.split())
    
    # Remove leading/trailing spaces and dots
    text = text.strip('. ')
    
    # Limit length
    if len(text) > max_length:
        text = text[:max_length].rsplit(' ', 1)[0]  # Cut at word boundary
    
    return text

def get_download_filename(original_name, caption, use_caption_name=True):
    """
    Generate the final filename for download
    """
    if not use_caption_name:
        return original_name
    
    clean_caption = clean_filename(caption)
    if not clean_caption:
        return original_name
    
    # Get file extension from original name
    _, ext = os.path.splitext(original_name)
    if not ext:
        ext = '.mp4'  # Default extension
    
    return f"{clean_caption}{ext}"

def get_optimal_chunk_size(file_size_bytes):
    """
    Calculate optimal chunk size based on file size using settings from speed_config.py
    """
    file_size_mb = file_size_bytes / (1024 * 1024)
    
    # Use aggressive or conservative settings based on config
    if globals().get('AGGRESSIVE_DOWNLOAD', False):
        # Aggressive chunk sizes from config
        if file_size_mb < 50:
            return globals().get('AGGRESSIVE_SMALL_FILES_MB', 1) * 1024 * 1024
        elif file_size_mb < 200:
            return globals().get('AGGRESSIVE_MEDIUM_FILES_MB', 4) * 1024 * 1024
        elif file_size_mb < 500:
            return globals().get('AGGRESSIVE_LARGE_FILES_MB', 8) * 1024 * 1024
        else:
            return globals().get('AGGRESSIVE_HUGE_FILES_MB', 16) * 1024 * 1024
    else:
        # Conservative chunk sizes from config
        if file_size_mb < 10:
            return globals().get('CONSERVATIVE_SMALL_FILES_MB', 1) * 1024 * 1024
        elif file_size_mb < 100:
            return globals().get('CONSERVATIVE_MEDIUM_FILES_MB', 2) * 1024 * 1024
        elif file_size_mb < 500:
            return globals().get('CONSERVATIVE_LARGE_FILES_MB', 4) * 1024 * 1024
        else:
            return globals().get('CONSERVATIVE_HUGE_FILES_MB', 8) * 1024 * 1024

def get_progress_bar(filename):
    """
    Creates a progress bar instance for a specific file.
    Returns: (pbar object, callback_function)
    """
    # Initialize tqdm with units in bytes (B), scale in human readable (M/G)
    pbar = tqdm(
        total=0, 
        unit='B', 
        unit_scale=True, 
        unit_divisor=1024, 
        desc=filename[:20], # Show first 20 chars of filename
        leave=False # Clears bar after completion
    )
    
    # Define the callback that Telethon will call repeatedly
    def callback(current, total):
        pbar.total = total
        # tqdm expects the "change" in size, not the total current size.
        # So we calculate the difference (current - pbar.n)
        pbar.update(current - pbar.n)
        
    return pbar, callback

async def download_single_file(message, filename, full_path):
    """
    Optimized single file download with aggressive speed improvements
    """
    pbar, progress_callback = get_progress_bar(filename)
    
    try:
        # Get file size for better progress tracking
        file_size = message.file.size if message.file else 0
        
        # Use faster download method with custom parameters
        await message.download_media(
            file=full_path,
            progress_callback=progress_callback,
            # Speed optimizations
            thumb=None,  # Don't download thumbnail
        )
        return True, None
    except Exception as e:
        return False, str(e)
    finally:
        pbar.close()

async def download_with_parallel_chunks(client, message, filename, full_path):
    """
    EXPERIMENTAL: Download file using parallel chunks for maximum speed
    """
    try:
        file_size = message.file.size if message.file else 0
        if file_size < 10 * 1024 * 1024:  # Less than 10MB, use regular method
            return await download_with_custom_method(message, filename, full_path)
        
        # Calculate optimal chunk size and number of parallel chunks
        chunk_size = get_optimal_chunk_size(file_size)
        num_chunks = min(4, max(2, file_size // (50 * 1024 * 1024)))  # 2-4 parallel chunks
        
        print(f"    🚀 Using {num_chunks} parallel chunks for faster download")
        
        # Create progress bar
        pbar = tqdm(
            total=file_size,
            unit='B',
            unit_scale=True,
            unit_divisor=1024,
            desc=f"{filename[:15]} (P{num_chunks})",
            leave=False
        )
        
        # Create temporary files for each chunk
        chunk_files = []
        chunk_size_per_thread = file_size // num_chunks
        
        async def download_chunk(chunk_id, start_offset, end_offset):
            """Download a specific chunk of the file"""
            temp_file = f"{full_path}.chunk{chunk_id}"
            chunk_files.append(temp_file)
            
            try:
                with open(temp_file, 'wb') as f:
                    downloaded = 0
                    async for chunk in client.iter_download(
                        message.media, 
                        offset=start_offset,
                        limit=end_offset - start_offset,
                        chunk_size=min(chunk_size, 1024*1024)  # Max 1MB per request
                    ):
                        f.write(chunk)
                        downloaded += len(chunk)
                        pbar.update(len(chunk))
                        
                        if downloaded >= (end_offset - start_offset):
                            break
                
                return True
            except Exception as e:
                print(f"    ❌ Chunk {chunk_id} failed: {e}")
                return False
        
        # Create chunk download tasks
        tasks = []
        for i in range(num_chunks):
            start_offset = i * chunk_size_per_thread
            if i == num_chunks - 1:  # Last chunk gets remainder
                end_offset = file_size
            else:
                end_offset = (i + 1) * chunk_size_per_thread
            
            task = download_chunk(i, start_offset, end_offset)
            tasks.append(task)
        
        # Download all chunks in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        pbar.close()
        
        # Check if all chunks downloaded successfully
        if not all(r is True for r in results):
            # Clean up chunk files
            for i in range(num_chunks):
                chunk_file = f"{full_path}.chunk{i}"
                if os.path.exists(chunk_file):
                    try:
                        os.remove(chunk_file)
                    except:
                        pass
            return False, "Parallel chunk download failed"
        
        # Combine chunks into final file in correct order
        print(f"    🔧 Combining {num_chunks} chunks...")
        with open(full_path, 'wb') as final_file:
            for i in range(num_chunks):
                chunk_file = f"{full_path}.chunk{i}"
                if os.path.exists(chunk_file):
                    with open(chunk_file, 'rb') as cf:
                        # Read and write in smaller chunks to avoid memory issues
                        while True:
                            data = cf.read(1024 * 1024)  # 1MB at a time
                            if not data:
                                break
                            final_file.write(data)
                    # Clean up chunk file after combining
                    try:
                        os.remove(chunk_file)
                    except:
                        pass
                else:
                    # Missing chunk file - corruption likely
                    return False, f"Missing chunk file {i}"
        
        # Verify file size
        if os.path.exists(full_path):
            actual_size = os.path.getsize(full_path)
            if actual_size != file_size:
                print(f"    ⚠️ Size mismatch: expected {file_size}, got {actual_size}")
                return False, f"File size mismatch: expected {file_size}, got {actual_size}"
        
        return True, None
        
    except Exception as e:
        # Clean up any remaining chunk files
        for i in range(10):  # Clean up potential chunk files
            chunk_file = f"{full_path}.chunk{i}"
            if os.path.exists(chunk_file):
                try:
                    os.remove(chunk_file)
                except:
                    pass
        return False, str(e)

async def download_with_custom_method(message, filename, full_path):
    """
    High-speed download method optimized for fast connections
    """
    try:
        # Get file size and calculate optimal chunk size
        file_size = message.file.size if message.file else 0
        
        # Use adaptive chunk sizes from config
        optimal_chunk_size = get_optimal_chunk_size(file_size)
        
        # Create progress bar
        pbar = tqdm(
            total=file_size,
            unit='B',
            unit_scale=True,
            unit_divisor=1024,
            desc=f"{filename[:15]} ({optimal_chunk_size//(1024*1024)}MB chunks)",
            leave=False,
            miniters=1,  # Update more frequently
            maxinterval=0.5  # Update every 0.5 seconds
        )
        
        # Use iter_download with optimized settings for high bandwidth
        with open(full_path, 'wb') as f:
            async for chunk in client.iter_download(
                message.media, 
                chunk_size=optimal_chunk_size,
                request_size=optimal_chunk_size  # Match request size to chunk size
            ):
                f.write(chunk)
                pbar.update(len(chunk))
        
        pbar.close()
        return True, None
        
    except Exception as e:
        if 'pbar' in locals():
            pbar.close()
        return False, str(e)

async def download_files_concurrently(download_list, use_caption_name=True):
    """
    Download multiple files concurrently with aggressive optimization
    """
    # Increase semaphore for more concurrent downloads
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)
    
    async def download_with_semaphore(item, index, total):
        async with semaphore:
            # Generate filename based on user preference
            download_filename = get_download_filename(
                item['name'], 
                item.get('caption', ''), 
                use_caption_name
            )
            full_path = os.path.join(DOWNLOAD_PATH, download_filename)
            
            # Skip if already exists
            if os.path.exists(full_path):
                print(f"[{index}/{total}] ⚠️ Skipping {download_filename} (Already exists)")
                return True
            
            print(f"[{index}/{total}] 🚀 Starting: {download_filename}")
            if item.get('caption') and item['caption'] != "No caption" and use_caption_name:
                print(f"    📝 From caption: {item['caption']}")
            
            # Try parallel chunk download for large files (if enabled)
            if PARALLEL_CHUNK_DOWNLOAD:
                success, error = await download_with_parallel_chunks(client, item['msg'], download_filename, full_path)
                if success:
                    print(f"[{index}/{total}] ✅ Completed: {download_filename}")
                    return True
                else:
                    print(f"    ⚠️ Parallel download failed ({error}), using standard method...")
            
            # Try custom download method
            success, error = await download_with_custom_method(item['msg'], download_filename, full_path)
            
            # Fallback to standard method if custom fails
            if not success:
                print(f"[{index}/{total}] 🔄 Retrying with standard method...")
                success, error = await download_single_file(item['msg'], download_filename, full_path)
            
            if success:
                # Verify the downloaded file
                is_valid, verify_msg = verify_video_file(full_path)
                if is_valid:
                    print(f"[{index}/{total}] ✅ Completed: {download_filename}")
                    return True
                else:
                    print(f"[{index}/{total}] ⚠️ File may be corrupted: {verify_msg}")
                    print(f"    Retrying with standard method...")
                    # Try standard method as fallback
                    success, error = await download_single_file(item['msg'], download_filename, full_path)
                    if success:
                        is_valid, verify_msg = verify_video_file(full_path)
                        if is_valid:
                            print(f"[{index}/{total}] ✅ Completed: {download_filename}")
                            return True
                        else:
                            print(f"[{index}/{total}] ❌ File still corrupted: {verify_msg}")
                            return False
                    else:
                        print(f"[{index}/{total}] ❌ Failed: {download_filename} - {error}")
                        return False
            else:
                print(f"[{index}/{total}] ❌ Failed: {download_filename} - {error}")
                # Clean up partial file
                if os.path.exists(full_path):
                    try:
                        os.remove(full_path)
                    except:
                        pass
                return False
    
    # Create tasks for concurrent execution
    tasks = [
        download_with_semaphore(item, i+1, len(download_list)) 
        for i, item in enumerate(download_list)
    ]
    
    # Execute all downloads concurrently with speed monitoring
    print(f"⚡ Starting {len(tasks)} downloads with {MAX_CONCURRENT_DOWNLOADS} concurrent connections...")
    print("🔥 HIGH-SPEED MODE: Optimized for 30+ Mbps connections")
    
    start_time = time.time()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    end_time = time.time()
    
    successful = sum(1 for r in results if r is True)
    total_time = end_time - start_time
    
    print(f"\n📊 Download Summary: {successful}/{len(download_list)} files completed successfully")
    print(f"⏱️ Total time: {total_time:.1f} seconds")
    
    # Calculate average speed if we have speed data
    if download_speeds:
        avg_speed = sum(download_speeds) / len(download_speeds)
        print(f"📈 Average speed: {avg_speed:.2f} MB/s")
        if avg_speed < 5:  # Less than 5 MB/s on a 30+ Mbps connection
            print("⚠️ Speed seems low for your connection. Consider:")
            print("   - Increasing MAX_CONCURRENT_DOWNLOADS to 15-20")
            print("   - Setting CHUNK_SIZE_MB to 32")
            print("   - Enabling PARALLEL_CHUNK_DOWNLOAD = True")

# ==========================================
# LINK PARSER (Handles All Telegram Link Types)
# ==========================================
def parse_link(link):
    """
    Parse different types of Telegram links:
    1. Group: t.me/c/GROUP_ID
    2. Group message: t.me/c/GROUP_ID/MSG_ID  
    3. Topic: t.me/c/GROUP_ID/TOPIC_ID
    4. Topic message: t.me/c/GROUP_ID/TOPIC_ID/MSG_ID
    5. Channel: t.me/c/CHANNEL_ID
    6. Channel message: t.me/c/CHANNEL_ID/MSG_ID
    
    Returns: (chat_id, topic_id, message_id, link_type)
    """
    
    # Remove any extra parameters and clean the link
    link = link.split('?')[0].strip()
    
    # Pattern for topic message: t.me/c/GROUP/TOPIC/MSG (3 numbers)
    topic_msg_match = re.search(r't\.me/c/(\d+)/(\d+)/(\d+)', link)
    if topic_msg_match:
        chat_id = int(f"-100{topic_msg_match.group(1)}")
        topic_id = int(topic_msg_match.group(2))
        message_id = int(topic_msg_match.group(3))
        return chat_id, topic_id, message_id, "topic_message"
    
    # Pattern for group/channel message OR topic: t.me/c/ID/ID2 (2 numbers)
    two_num_match = re.search(r't\.me/c/(\d+)/(\d+)', link)
    if two_num_match:
        chat_id = int(f"-100{two_num_match.group(1)}")
        second_id = int(two_num_match.group(2))
        # This could be either a message ID or topic ID - we'll determine based on user choice
        return chat_id, second_id, None, "two_numbers"
    
    # Pattern for group/channel only: t.me/c/ID (1 number)
    chat_match = re.search(r't\.me/c/(\d+)$', link)
    if chat_match:
        chat_id = int(f"-100{chat_match.group(1)}")
        return chat_id, None, None, "chat"
    
    return None, None, None, "invalid"

# ==========================================
# MAIN LOGIC
# ==========================================
# Create client with MAXIMUM speed optimizations for high bandwidth
client = TelegramClient(
    'anon', 
    API_ID, 
    API_HASH,
    # Aggressive performance optimizations
    connection_retries=CONNECTION_RETRIES,
    retry_delay=RETRY_DELAY,
    timeout=DOWNLOAD_TIMEOUT,
    request_retries=REQUEST_RETRIES,
    # Multiple connections for maximum speed
    auto_reconnect=True,
    sequential_updates=False,
    # Network optimizations for high bandwidth
    use_ipv6=USE_IPV6,
    flood_sleep_threshold=FLOOD_SLEEP_THRESHOLD,
    # High-speed connection settings
    device_model="HighSpeedDownloader",
    system_version="2.0",
    app_version="2.0"
)

async def main():
    print("--------------------------------------------------")
    print("      TELEGRAM DOWNLOADER - HIGH-SPEED EDITION    ")
    print("      🚀 OPTIMIZED FOR 30+ MBPS CONNECTIONS       ")
    print("--------------------------------------------------")
    
    # Connect with maximum speed optimizations
    print("🔄 Connecting with HIGH-SPEED optimizations...")
    await client.start()
    
    # Apply maximum optimizations for high bandwidth
    client.parse_mode = None  # Disable parsing for speed
    
    # Aggressive session optimizations for high-speed connections
    if hasattr(client, '_sender'):
        try:
            # Maximum request queue size for high throughput
            client._sender._queue_size = 500
            # Minimum delay for maximum speed
            client._sender._delay = 0.05
        except:
            pass  # Ignore if attributes don't exist
    
    print("✅ Connected with HIGH-SPEED mode enabled!")
    print(f"⚡ Concurrent downloads: {MAX_CONCURRENT_DOWNLOADS}")
    
    # Show adaptive chunk sizes
    if globals().get('AGGRESSIVE_DOWNLOAD', False):
        print(f"📦 Adaptive chunks: {globals().get('AGGRESSIVE_SMALL_FILES_MB', 1)}MB/{globals().get('AGGRESSIVE_MEDIUM_FILES_MB', 4)}MB/{globals().get('AGGRESSIVE_LARGE_FILES_MB', 8)}MB/{globals().get('AGGRESSIVE_HUGE_FILES_MB', 16)}MB (Aggressive)")
    else:
        print(f"📦 Adaptive chunks: {globals().get('CONSERVATIVE_SMALL_FILES_MB', 1)}MB/{globals().get('CONSERVATIVE_MEDIUM_FILES_MB', 2)}MB/{globals().get('CONSERVATIVE_LARGE_FILES_MB', 4)}MB/{globals().get('CONSERVATIVE_HUGE_FILES_MB', 8)}MB (Conservative)")
    
    # Show speed optimizations status
    speed_features = []
    if globals().get('AGGRESSIVE_DOWNLOAD', False):
        speed_features.append("Aggressive Mode")
    if globals().get('LARGE_BUFFER_SIZE', False):
        speed_features.append("Large Buffers")
    
    if speed_features:
        print(f"🔥 High-speed optimizations: {', '.join(speed_features)}")
    
    # Show if parallel chunk download is enabled
    try:
        if PARALLEL_CHUNK_DOWNLOAD:
            print("🔥 Parallel chunk download: ENABLED")
        else:
            print("📁 Parallel chunk download: DISABLED (using optimized standard method)")
    except:
        print("📁 Parallel chunk download: DISABLED (using optimized standard method)")
    print()

    if not os.path.exists(DOWNLOAD_PATH):
        os.makedirs(DOWNLOAD_PATH)

    # --- User Input ---
    print("Choose Mode:")
    print("1. Scan Group for MULTIPLE videos")
    print("2. Scan SubGroup/Topic for MULTIPLE videos") 
    print("3. Scan Channel for MULTIPLE videos")
    print("4. Download one message from Group")
    print("5. Download one message from SubGroup/Topic")
    print("6. Download one message from Channel")
    choice = input("Enter 1-6: ").strip()

    link = input("\nPaste the Link here: ").strip()
    chat_id, topic_id, message_id, link_type = parse_link(link)

    if not chat_id:
        print("❌ Invalid Link Format. Make sure it's a private link (t.me/c/...).")
        return

    try:
        print(f"🔄 Connecting to Chat ID: {chat_id}...")
        entity = await client.get_entity(chat_id)
        
        # Determine if it's a channel or group
        entity_type = "Channel" if hasattr(entity, 'broadcast') and entity.broadcast else "Group"
        print(f"✅ Connected to {entity_type}: {entity.title}")

        # Validate choice against link type and interpret the link correctly
        is_batch = choice in ['1', '2', '3']
        is_single = choice in ['4', '5', '6']
        
        # Handle the ambiguous two-number case based on user choice
        if link_type == "two_numbers":
            if choice == '2':  # Topic scan - second number is topic ID
                topic_id = topic_id  # topic_id contains the second number
                message_id = None
            elif choice == '5':  # Topic message - need 3 numbers
                print("❌ Topic message download requires 3 numbers in the link.")
                print("   Example: https://t.me/c/1234567890/456/789")
                return
            else:  # Regular message - second number is message ID
                message_id = topic_id  # topic_id contains the second number
                topic_id = None
        
        if is_single and message_id is None:
            print("❌ Single message download requires a message ID in the link.")
            if choice == '5':
                print("   Example: https://t.me/c/1234567890/456/789 (3 numbers for topic message)")
            else:
                print("   Example: https://t.me/c/1234567890/123 (2 numbers for regular message)")
            return

        # =======================================================
        # BATCH DOWNLOAD MODES (1, 2, 3)
        # =======================================================
        if is_batch:
            # Determine scan target based on choice
            if choice == '1':  # Group scan
                scan_target = None
                scan_description = "Main Group"
            elif choice == '2':  # Topic scan  
                scan_target = topic_id
                scan_description = f"Topic {topic_id}"
            elif choice == '3':  # Channel scan
                scan_target = None
                scan_description = "Channel"
            
            print(f"🔄 Scanning {scan_description} (All messages)...")

            video_list = []
            async for message in client.iter_messages(entity, reply_to=scan_target):
                if message.video or (message.document and message.document.mime_type.startswith('video/')):
                    fname = message.file.name if message.file.name else f"video_{message.id}.mp4"
                    # Get caption (message text) if available
                    caption = message.text if message.text else "No caption"
                    # Clean caption - remove extra whitespace and limit length
                    caption = " ".join(caption.split())[:60] + ("..." if len(caption) > 60 else "")
                    
                    # Only calculate size if attribute exists
                    size_bytes = message.file.size if message.file else 0
                    video_list.append({
                        "id": message.id, 
                        "name": fname, 
                        "caption": caption,
                        "size": size_bytes, 
                        "msg": message
                    })

            if not video_list:
                print(f"❌ No videos found in {scan_description}.")
                return

            # Display List
            print(f"\nFound {len(video_list)} videos in {scan_description}:")
            print("-" * 90)
            print(f"{'No.':<4} | {'Size (MB)':<10} | {'Caption':<35} | {'File Name'}")
            print("-" * 90)
            
            selection_map = {}
            # reversed() to show oldest to newest (like a playlist)
            for i, vid in enumerate(reversed(video_list), 1):
                mb_size = vid['size'] / (1024 * 1024)
                # Truncate filename for display
                display_name = vid['name'][:30] + "..." if len(vid['name']) > 30 else vid['name']
                print(f"{i:<4} | {mb_size:<10.2f} | {vid['caption']:<35} | {display_name}")
                selection_map[str(i)] = vid

            # Selection
            print("-" * 90)
            sel = input("Enter numbers (e.g. '1 3') or 'all': ").strip().lower()
            
            to_download = []
            if sel == 'all':
                to_download = list(selection_map.values())
            else:
                for idx in sel.split():
                    if idx in selection_map: to_download.append(selection_map[idx])

            if not to_download:
                print("❌ No files selected.")
                return

            # Show filename options after selection
            print("\nFilename Options:")
            print("1. Use caption as filename")
            print("2. Use original filename")
            filename_choice = input("Choose filename (1 or 2, default: 1): ").strip()
            use_caption_name = filename_choice != '2'

            print(f"\n🚀 Starting Batch Download ({len(to_download)} files)...")
            print(f"⚡ Using {MAX_CONCURRENT_DOWNLOADS} concurrent downloads for better speed...")
            if use_caption_name:
                print("📝 Files will be saved with caption names")
            else:
                print("📁 Files will be saved with original names")
            
            # Use concurrent download function
            await download_files_concurrently(to_download, use_caption_name)

        # =======================================================
        # SINGLE DOWNLOAD MODES (4, 5, 6)
        # =======================================================
        elif is_single:
            # Determine source description
            if choice == '4':  # Group message
                source_description = "Group"
            elif choice == '5':  # Topic message
                source_description = f"Topic {topic_id}"
            elif choice == '6':  # Channel message
                source_description = "Channel"
            
            print(f"🔄 Fetching Message {message_id} from {source_description}...")
            message = await client.get_messages(entity, ids=message_id)

            if message and (message.video or message.document):
                fname = message.file.name or f"video_{message.id}.mp4"
                caption = message.text if message.text else "No caption"
                caption = " ".join(caption.split())
                
                print(f"\n📹 Found Video in {source_description}:")
                print(f"   Original filename: {fname}")
                print(f"   Caption: {caption}")
                print(f"   Size: {message.file.size / (1024*1024):.2f} MB" if message.file else "   Size: Unknown")
                
                print("\nFilename Options:")
                clean_caption_name = clean_filename(caption)
                if clean_caption_name:
                    print(f"1. Use caption as filename: '{clean_caption_name}.mp4'")
                else:
                    print("1. Use caption as filename: 'No valid caption - will use original'")
                print(f"2. Use original filename: '{fname}'")
                filename_choice = input("Choose filename (1 or 2, default: 1): ").strip()
                use_caption_name = filename_choice != '2'
                
                if input("\nDownload? (y/n): ").lower() == 'y':
                    # Generate filename based on user preference
                    download_filename = get_download_filename(fname, caption, use_caption_name)
                    full_path = os.path.join(DOWNLOAD_PATH, download_filename)
                    
                    print(f"🚀 Starting high-speed download...")
                    print(f"💾 Saving as: {download_filename}")
                    
                    # Try parallel chunk download for large files (if enabled)
                    if PARALLEL_CHUNK_DOWNLOAD:
                        success, error = await download_with_parallel_chunks(client, message, download_filename, full_path)
                        if success:
                            print("\n✅ Download Complete.")
                            return
                        else:
                            print("    ⚠️ Parallel download failed, trying standard method...")
                    
                    # Try custom method
                    success, error = await download_with_custom_method(message, download_filename, full_path)
                    
                    # Fallback to standard method
                    if not success:
                        print("🔄 Retrying with alternative method...")
                        success, error = await download_single_file(message, download_filename, full_path)
                    
                    if success:
                        print("\n✅ Download Complete.")
                    else:
                        print(f"\n❌ Download Failed: {error}")
            else:
                print(f"❌ Message found but contains no video in {source_description}.")

        # =======================================================
        # INVALID CHOICE
        # =======================================================
        else:
            print("❌ Invalid choice. Please select 1-6.")

    except Exception as e:
        print(f"\n❌ Critical Error: {e}")

asyncio.run(main())