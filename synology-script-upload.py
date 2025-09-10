#!/usr/bin/env python3
"""
Synology NAS File Upload Script
Uploads files to Synology NAS using the File Station API
"""

import requests
import json
import os
import sys
from pathlib import Path
import argparse
from datetime import datetime
import logging

class SynologyUploader:
    def __init__(self, nas_host, username, password, port=5000, use_https=False):
        """
        Initialize Synology API client
        
        Args:
            nas_host: IP address or hostname of your Synology NAS (can include https://)
            username: Synology username
            password: Synology password
            port: Port number (default: 5000 for HTTP, 5001 for HTTPS)
            use_https: Whether to use HTTPS
        """
        # Handle URLs that already include protocol
        if nas_host.startswith('http://') or nas_host.startswith('https://'):
            from urllib.parse import urlparse
            parsed = urlparse(nas_host)
            self.nas_host = parsed.hostname
            self.port = parsed.port or (443 if parsed.scheme == 'https' else 80)
            self.protocol = parsed.scheme
        else:
            self.nas_host = nas_host
            self.username = username
            self.password = password
            self.port = port
            self.protocol = "https" if use_https else "http"
        
        self.username = username
        self.password = password
        self.base_url = f"{self.protocol}://{self.nas_host}:{self.port}/webapi"
        self.session_id = None
        self.session = requests.Session()
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def login(self):
        """Authenticate with Synology NAS"""
        login_url = f"{self.base_url}/auth.cgi"
        
        params = {
            'api': 'SYNO.API.Auth',
            'version': '3',
            'method': 'login',
            'account': self.username,
            'passwd': self.password,
            'session': 'FileStation',
            'format': 'sid'
        }
        
        try:
            response = self.session.get(login_url, params=params, verify=False)
            response.raise_for_status()
            
            result = response.json()
            if result.get('success'):
                self.session_id = result['data']['sid']
                self.logger.info("Successfully authenticated with Synology NAS")
                return True
            else:
                self.logger.error(f"Login failed: {result.get('error', 'Unknown error')}")
                return False
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Network error during login: {e}")
            return False
        except json.JSONDecodeError:
            self.logger.error("Invalid response format during login")
            return False

    def logout(self):
        """Logout from Synology NAS"""
        if not self.session_id:
            return
            
        logout_url = f"{self.base_url}/auth.cgi"
        params = {
            'api': 'SYNO.API.Auth',
            'version': '3',
            'method': 'logout',
            'session': 'FileStation',
            '_sid': self.session_id
        }
        
        try:
            self.session.get(logout_url, params=params, verify=False)
            self.logger.info("Logged out from Synology NAS")
        except:
            pass  # Ignore logout errors

    def create_folder(self, folder_path):
        """Create a folder on the NAS if it doesn't exist"""
        create_folder_url = f"{self.base_url}/entry.cgi"
        
        params = {
            'api': 'SYNO.FileStation.CreateFolder',
            'version': '2',
            'method': 'create',
            'folder_path': os.path.dirname(folder_path),
            'name': os.path.basename(folder_path),
            '_sid': self.session_id
        }
        
        try:
            response = self.session.post(create_folder_url, data=params, verify=False)
            result = response.json()
            
            if result.get('success') or result.get('error', {}).get('code') == 414:  # 414 = folder already exists
                return True
            else:
                self.logger.warning(f"Could not create folder {folder_path}: {result.get('error', 'Unknown error')}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error creating folder: {e}")
            return False

    def upload_file(self, local_file_path, remote_folder_path="/", overwrite=True):
        """
        Upload a file to Synology NAS
        
        Args:
            local_file_path: Path to the local file
            remote_folder_path: Destination folder on NAS (default: root)
            overwrite: Whether to overwrite existing files
        """
        if not os.path.exists(local_file_path):
            self.logger.error(f"Local file does not exist: {local_file_path}")
            return False
            
        if not self.session_id:
            self.logger.error("Not authenticated. Please login first.")
            return False

        # Create remote folder if needed
        if remote_folder_path != "/":
            self.create_folder(remote_folder_path)

        upload_url = f"{self.base_url}/entry.cgi"
        
        params = {
            'api': 'SYNO.FileStation.Upload',
            'version': '2',
            'method': 'upload',
            'path': remote_folder_path,
            'overwrite': 'true' if overwrite else 'false',
            '_sid': self.session_id
        }
        
        # Add timestamp to filename to prevent overwrites
        original_filename = os.path.basename(local_file_path)
        name, ext = os.path.splitext(original_filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}{ext}"
        
        try:
            with open(local_file_path, 'rb') as f:
                files = {'file': (filename, f, 'application/octet-stream')}
                
                self.logger.info(f"Uploading {filename} to {remote_folder_path}")
                response = self.session.post(upload_url, data=params, files=files, verify=False)
                
                result = response.json()
                if result.get('success'):
                    self.logger.info(f"Successfully uploaded {filename}")
                    return True
                else:
                    self.logger.error(f"Upload failed: {result.get('error', 'Unknown error')}")
                    return False
                    
        except Exception as e:
            self.logger.error(f"Error uploading file: {e}")
            return False

    def upload_logs(self, log_patterns, remote_base_folder="/logs"):
        """
        Upload multiple log files matching patterns
        
        Args:
            log_patterns: List of file patterns (can include wildcards)
            remote_base_folder: Base folder on NAS for logs
        """
        if not isinstance(log_patterns, list):
            log_patterns = [log_patterns]
            
        success_count = 0
        total_count = 0
        
        for pattern in log_patterns:
            # Handle absolute paths by using glob module instead of Path.glob
            import glob
            files = [Path(f) for f in glob.glob(pattern)]
            self.logger.info(f"Pattern: {pattern}, Found files: {[str(f) for f in files]}")
            
            for file_path in files:
                if file_path.is_file():
                    # Create timestamped folder structure
                    timestamp = datetime.now().strftime("%Y/%m/%d")
                    remote_folder = f"{remote_base_folder}/{timestamp}"
                    
                    total_count += 1
                    if self.upload_file(str(file_path), remote_folder):
                        success_count += 1
        
        self.logger.info(f"Upload completed: {success_count}/{total_count} files uploaded successfully")
        return success_count == total_count

def create_test_logs():
    """Create sample test log files for testing"""
    test_dir = Path('./test_logs')
    test_dir.mkdir(exist_ok=True)
    
    # Create sample log files
    sample_logs = [
        'app.log',
        'error.log', 
        'access.log',
        'laravel.log'
    ]
    
    for log_name in sample_logs:
        log_file = test_dir / log_name
        with open(log_file, 'w') as f:
            f.write(f"[{datetime.now()}] Sample log entry for {log_name}\n")
            f.write(f"[{datetime.now()}] Another log entry\n")
            f.write(f"[{datetime.now()}] Test data for upload\n")
    
    return test_dir

def main():
    parser = argparse.ArgumentParser(description='Upload files to Synology NAS')
    parser.add_argument('--host', required=True, help='NAS hostname or IP address')
    parser.add_argument('--username', required=True, help='Synology username')
    parser.add_argument('--password', required=True, help='Synology password')
    parser.add_argument('--port', type=int, default=5000, help='Port number (default: 5000)')
    parser.add_argument('--https', action='store_true', help='Use HTTPS')
    parser.add_argument('--file', help='Single file to upload')
    parser.add_argument('--logs', nargs='+', help='Log file patterns to upload')
    parser.add_argument('--remote-folder', default='/logs', help='Remote folder path')
    parser.add_argument('--create-test-logs', action='store_true', help='Create sample test log files')
    parser.add_argument('--test-mode', action='store_true', help='Validate configuration without uploading')
    
    args = parser.parse_args()
    
    # Create test logs if requested
    if args.create_test_logs:
        test_dir = create_test_logs()
        print(f"Test logs created in {test_dir}/")
        print("You can now test with: --logs './test_logs/*.log'")
        return
    
    # Test mode - validate without uploading
    if args.test_mode:
        print("Running in test mode - validating configuration...")
        if args.logs:
            print("Files that would be uploaded:")
            for pattern in args.logs:
                files = list(Path().glob(pattern))
                for file_path in files:
                    if file_path.is_file():
                        print(f"  - {file_path} ({os.path.getsize(file_path)} bytes)")
        elif args.file and os.path.exists(args.file):
            print(f"  - {args.file} ({os.path.getsize(args.file)} bytes)")
        return
    
    # Require credentials for actual upload
    if not all([args.host, args.username, args.password]):
        print("Error: --host, --username, and --password are required for upload")
        print("Use --create-test-logs to create sample files")
        print("Use --test-mode to validate without uploading")
        sys.exit(1)
    
    # Initialize uploader
    uploader = SynologyUploader(
        nas_host=args.host,
        username=args.username,
        password=args.password,
        port=args.port,
        use_https=args.https
    )
    
    # Login
    if not uploader.login():
        sys.exit(1)
    
    try:
        if args.file:
            # Upload single file
            success = uploader.upload_file(args.file, args.remote_folder)
        elif args.logs:
            # Upload log files
            success = uploader.upload_logs(args.logs, args.remote_folder)
        else:
            print("Please specify either --file or --logs")
            sys.exit(1)
            
        sys.exit(0 if success else 1)
        
    finally:
        uploader.logout()

if __name__ == "__main__":
    main()