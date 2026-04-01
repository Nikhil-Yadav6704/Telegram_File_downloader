#!/usr/bin/env python3
"""
Simple setup script for Telegram Downloader
Installs all required dependencies
"""

import sys
import subprocess
import os

def print_header():
    print("=" * 50)
    print("    TELEGRAM DOWNLOADER SETUP")
    print("=" * 50)
    print()

def check_python():
    """Check Python version"""
    print("🔍 Checking Python version...")
    
    if sys.version_info < (3, 7):
        print(f"❌ Python 3.7+ required. Current: {sys.version}")
        print("   Please install Python 3.7+ from https://python.org")
        return False
    
    print(f"✅ Python {sys.version.split()[0]} - OK!")
    return True

def install_packages():
    """Install required packages"""
    print("\n📦 Installing required packages...")
    
    packages = [
        "telethon>=1.28.0",
        "tqdm>=4.64.0", 
        "aiofiles>=23.0.0"
    ]
    
    for package in packages:
        print(f"   Installing {package.split('>=')[0]}...")
        try:
            subprocess.run([
                sys.executable, "-m", "pip", "install", package
            ], check=True, capture_output=True)
            print(f"   ✅ {package.split('>=')[0]} installed!")
        except subprocess.CalledProcessError:
            print(f"   ❌ Failed to install {package}")
            return False
    
    return True

def install_speed_booster():
    """Install cryptg for faster downloads"""
    print("\n⚡ Installing speed booster (cryptg)...")
    try:
        subprocess.run([
            sys.executable, "-m", "pip", "install", "cryptg"
        ], check=True, capture_output=True)
        print("   ✅ Speed booster installed!")
        return True
    except subprocess.CalledProcessError:
        print("   ⚠️ Speed booster failed (optional)")
        return False

def main():
    print_header()
    
    if not check_python():
        input("\nPress Enter to exit...")
        return
    
    if not install_packages():
        print("\n❌ Setup failed!")
        input("Press Enter to exit...")
        return
    
    install_speed_booster()  # Optional, don't fail if it doesn't work
    
    print("\n" + "=" * 50)
    print("🎉 SETUP COMPLETE!")
    print("=" * 50)
    print("\nNext steps:")
    print("1. Double-click 'run.bat' to start the downloader")
    print("2. Paste your Telegram link when prompted")
    print("3. Enjoy fast downloads!")
    print("\n💡 Edit 'speed_config.py' to adjust settings")
    
    input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()