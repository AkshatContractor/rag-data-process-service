import logging
from service.DocumentProcessService import DocumentService

logger = logging.getLogger("gcs-ingest")
service = DocumentService()

def process_gcs_file(event, context):
    """
    GCP Cloud Function entry point.
    Triggered on file upload to GCS bucket.
    Supports both legacy and EventArc event formats.
    """
    print("Received event:", event)  # DEBUG
    print("Context:", context)       # DEBUG

    # Support both event formats
    data = event.get("data", event)

    bucket_name = data.get("bucket")
    file_name = data.get("name")

    print(f"Parsed bucket={bucket_name}, file={file_name}")  # DEBUG

    if not bucket_name or not file_name:
        print("Invalid event: missing bucket or file name.")
        logger.error("Invalid event: missing bucket or file name.")
        return

    if file_name.endswith("/"):
        print(f"Skipping directory-like object: {file_name}")
        logger.info(f"Skipping directory-like object: {file_name}")
        return

    if not (file_name.lower().endswith(".pdf") or file_name.lower().endswith(".txt")):
        print(f"Skipping unsupported file type: {file_name}")
        logger.info(f"Skipping unsupported file type: {file_name}")
        return

    print(f"Triggered by: gs://{bucket_name}/{file_name}")
    logger.info(f"Triggered by upload: gs://{bucket_name}/{file_name}")

    try:
        print("Downloading file from GCS…")  # DEBUG
        file_bytes = service.download_from_gcs(bucket_name, file_name)

        print("Running document processing pipeline…")  # DEBUG
        result = service.process_document(file_bytes, file_name, bucket_name)

        print(f"Processed successfully: {result}")  # DEBUG
        logger.info(f"Processed successfully: {result}")

    except Exception as e:
        print(f"Error: {e}")  # DEBUG
        logger.exception(f"Error processing file {file_name}: {e}")
        raise
