from fastapi import FastAPI, Request
from controller.DocumentProcessController import router as document_router
from service.DocumentProcessService import DocumentService

app = FastAPI(
    title="Document Processing API",
    version="1.0.0",
    description="Gemini + Qdrant based document ingestion service",
)

app.include_router(document_router)
service = DocumentService()


@app.get("/")
def health_check():
    return {"status": "ok", "message": "Document processing service is live"}

@app.post("/gcs-event")
async def gcs_event(request: Request):
    event = await request.json()
    print("Received EventArc event:", event)

    # EventArc sends the GCS object directly, not nested in "data"
    bucket_name = event.get("bucket")
    file_name = event.get("name")

    if not bucket_name or not file_name:
        return {"status": "ignored", "reason": "Missing bucket or file name"}

    if not (file_name.lower().endswith(".pdf") or file_name.lower().endswith(".txt")):
        return {"status": "ignored", "reason": "Unsupported file type"}

    print(f"Triggered by upload: gs://{bucket_name}/{file_name}")

    try:
        file_bytes = service.download_from_gcs(bucket_name, file_name)
        result = service.process_document(file_bytes, file_name, bucket_name)
        print("Processing result:", result)
        return {"status": "processed", "file": file_name, "details": result}
    except Exception as e:
        print(f"Error: {e}")
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
