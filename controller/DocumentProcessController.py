from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from service.DocumentProcessService import DocumentService

router = APIRouter(prefix="/documents", tags=["Documents"])
service = DocumentService()


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    bucket_name: str = Form(None)
):
    try:
        file_bytes = await file.read()
        result = service.process_document(file_bytes, file.filename, bucket_name)
        return {
            "status": "success",
            "message": f"File '{file.filename}' processed successfully.",
            "details": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
