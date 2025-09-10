# Synology NAS File Upload Script

Upload files to Synology NAS using the File Station API with automatic timestamping to prevent overwrites.

## Features

- Upload single files or multiple log files
- Automatic timestamp addition to prevent file overwrites
- Creates timestamped folder structures for log uploads
- Supports both HTTP and HTTPS connections
- Session-based authentication with proper logout

## Requirements

- Python 3.6+
- `requests` library

## Installation

1. Clone or download this script
2. Create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install required dependencies:
   ```bash
   pip install requests
   ```

## Usage

### Upload Single File

```bash
source venv/bin/activate && python3 synology-script-upload.py \
  --host https://your-nas-hostname-or-ip/ \
  --username your-username \
  --password your-password \
  --file "/path/to/your/file.log" \
  --remote-folder "/destination/folder"
```

### Upload Multiple Log Files

```bash
source venv/bin/activate && python3 synology-script-upload.py \
  --host https://your-nas-hostname-or-ip/ \
  --username your-username \
  --password your-password \
  --logs "/path/to/logs/*.log" "/path/to/other/*.log" \
  --remote-folder "/logs"
```

### Command Line Arguments

- `--host`: NAS hostname or IP address (supports full URLs like `https://nas.example.com/`)
- `--username`: Synology username
- `--password`: Synology password
- `--port`: Port number (default: 5000 for HTTP, 5001 for HTTPS)
- `--https`: Use HTTPS connection
- `--file`: Single file to upload
- `--logs`: Log file patterns to upload (supports wildcards)
- `--remote-folder`: Destination folder on NAS (default: `/logs`)
- `--create-test-logs`: Create sample test log files
- `--test-mode`: Validate configuration without uploading

## Examples

### Upload Laravel Log
```bash
source venv/bin/activate && python3 synology-script-upload.py \
  --host https://synology.apnetwork.la/ \
  --username "you-user" \
  --password "your-password" \
  --file "/path/to/laravel.log" \
  --remote-folder "/home/abc"
```

### Test Mode (Dry Run)
```bash
python3 synology-script-upload.py \
  --host your-nas \
  --username user \
  --password pass \
  --test-mode \
  --logs "/path/to/*.log"
```

### Create Test Files
```bash
python3 synology-script-upload.py --create-test-logs
```

## File Naming

Uploaded files automatically include timestamps to prevent overwrites:
- `laravel.log` → `laravel_20250910_150625.log`
- `app.log` → `app_20250910_150625.log`

## Folder Structure

When uploading logs, the script creates timestamped folders:
```
/logs/
├── 2025/
│   └── 09/
│       └── 10/
│           ├── laravel_20250910_150625.log
│           └── app_20250910_150630.log
```

## Error Handling

- **401 Unauthorized**: Check username/password and folder permissions
- **408 Timeout**: Large file upload timeout (increase connection timeout if needed)
- **400 Bad Request**: Cannot create folder (check permissions)

## Security Notes

- SSL certificate verification is disabled for self-signed certificates
- Use HTTPS when possible for secure connections
- Store credentials securely, consider environment variables

## Troubleshooting

1. **Permission Errors**: Ensure the user has write access to the destination folder
2. **Connection Issues**: Verify NAS hostname/IP and network connectivity
3. **Large Files**: May timeout - consider splitting large files
4. **SSL Warnings**: Normal for self-signed certificates, upload still works

## License

MIT License