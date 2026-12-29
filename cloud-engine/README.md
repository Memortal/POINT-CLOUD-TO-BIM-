# Private cloud ingestion

Run on a private remote worker with sufficient disk space. Install requirements and configure Google Application Default Credentials with read-only Drive scope and access to the source files. Set SCAN_DRIVE_FILE_IDS to a JSON array of E57 file IDs through private runtime configuration. Set SCAN_DATA_DIR to a private mounted volume. Run python drive_ingestion.py.

Never commit credentials, file IDs, scans, or derived geometry. The current module downloads inputs in bounded chunks and checks file size. E57 decoding, 3D visualization, reconstruction and deployment are not implemented yet. This module has not been integration tested.
