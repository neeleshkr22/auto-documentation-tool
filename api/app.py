"""
FastAPI Web Service for Video Documentation Pipeline
Allows users to upload videos with their own OpenAI API key
and download generated PDF documentation.
"""
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import uvicorn

from .schemas import UploadResponse, JobStatusResponse, HealthResponse
from .jobs import job_manager
from .storage import storage

app = FastAPI(
    title="Video Documentation API",
    description="Generate user documentation from screen recording videos using AI",
    version="1.0.0"
)

# Enable CORS for internal team access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your internal domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=HealthResponse)
async def root():
    """Root endpoint - health check"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now()
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now()
    )


@app.post("/upload", response_model=UploadResponse)
async def upload_video(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(..., description="Video file (MP4, MOV, AVI, etc.)"),
    openai_api_key: str = Form(..., description="Your OpenAI API key"),
    user_context: str = Form(None, description="Optional context about the video (e.g., 'Tutorial for creating forms in Joget')")
):
    """
    Upload a video file for processing
    
    **Required:**
    - video: Video file to process
    - openai_api_key: Your OpenAI API key (will not be stored)
    
    **Optional:**
    - user_context: Additional context to help the AI understand the video better
    
    **Returns:**
    - job_id: Use this to check status and download results
    """
    # Validate file type
    if not video.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    allowed_extensions = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv"}
    file_ext = video.filename[video.filename.rfind("."):].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Validate API key format (basic check)
    if not openai_api_key.startswith("sk-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid OpenAI API key format. Key should start with 'sk-'"
        )
    
    try:
        # Read and save file
        file_content = await video.read()
        job_id, video_path = storage.save_upload(file_content, video.filename)
        
        # Create job
        job = job_manager.create_job(job_id)
        
        # Start background processing
        background_tasks.add_task(
            job_manager.process_job,
            job_id,
            video_path,
            openai_api_key,
            user_context
        )
        
        return UploadResponse(
            job_id=job_id,
            status="pending",
            message=f"Video uploaded successfully. Processing started for: {video.filename}"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Check the status of a processing job
    
    **Parameters:**
    - job_id: The job ID returned from /upload endpoint
    
    **Returns:**
    - Job status information including progress percentage
    """
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        message=job.message,
        error=job.error,
        created_at=job.created_at,
        completed_at=job.completed_at,
        pdf_ready=job.pdf_ready
    )


@app.get("/download/{job_id}")
async def download_documentation(job_id: str, format: str = "pdf"):
    """
    Download the generated documentation
    
    **Parameters:**
    - job_id: The job ID returned from /upload endpoint
    - format: "pdf" (default) or "markdown" or "zip" (markdown + images)
    
    **Returns:**
    - PDF file, Markdown file, or ZIP archive with markdown and images
    """
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Documentation not ready. Current status: {job.status}"
        )
    
    if format == "pdf":
        pdf_path = storage.get_pdf_path(job_id)
        if not pdf_path or not pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF file not found")
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename="documentation.pdf"
        )
    
    elif format == "markdown":
        md_path = storage.get_markdown_path(job_id)
        if not md_path or not md_path.exists():
            raise HTTPException(status_code=404, detail="Markdown file not found")
        return FileResponse(
            path=md_path,
            media_type="text/markdown",
            filename="user_documentation.md"
        )
    
    elif format == "zip":
        # Create ZIP with markdown and images
        import zipfile
        import tempfile
        
        md_path = storage.get_markdown_path(job_id)
        img_dir = storage.get_images_dir(job_id)
        
        if not md_path or not md_path.exists():
            raise HTTPException(status_code=404, detail="Markdown file not found")
        
        # Create temporary ZIP file
        temp_zip = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
        temp_zip.close()
        
        with zipfile.ZipFile(temp_zip.name, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add markdown
            zipf.write(md_path, "user_documentation.md")
            
            # Add images if they exist
            if img_dir and img_dir.exists():
                for img_file in img_dir.glob("*.png"):
                    zipf.write(img_file, f"documentation_images/{img_file.name}")
        
        return FileResponse(
            path=temp_zip.name,
            media_type="application/zip",
            filename="documentation.zip"
        )
    
    else:
        raise HTTPException(status_code=400, detail=f"Invalid format: {format}. Use 'pdf', 'markdown', or 'zip'")


@app.delete("/cleanup/{job_id}")
async def cleanup_job(job_id: str):
    """
    Clean up all files associated with a job
    
    **Parameters:**
    - job_id: The job ID to clean up
    
    **Note:** Call this after downloading to free up server space
    """
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    try:
        storage.cleanup_job(job_id)
        return {"message": "Job files cleaned up successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
