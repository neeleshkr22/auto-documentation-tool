"""
Background job management and processing
"""
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional
import traceback

from .storage import storage
from video_doc.pipeline import process_video
from .pdf_generator_perfect import convert_markdown_to_pdf


class JobStatus:
    """Job status tracker"""
    def __init__(self, job_id: str):
        self.job_id = job_id
        self.status = "pending"  # pending, processing, completed, failed
        self.progress = 0
        self.message = "Job queued"
        self.error: Optional[str] = None
        self.created_at = datetime.now()
        self.completed_at: Optional[datetime] = None
        self.pdf_ready = False


class JobManager:
    """Manages background video processing jobs"""
    
    def __init__(self):
        self.jobs: Dict[str, JobStatus] = {}
    
    def create_job(self, job_id: str) -> JobStatus:
        """Create a new job"""
        job = JobStatus(job_id)
        self.jobs[job_id] = job
        return job
    
    def get_job(self, job_id: str) -> Optional[JobStatus]:
        """Get job status"""
        return self.jobs.get(job_id)
    
    async def process_job(
        self,
        job_id: str,
        video_path: Path,
        openai_api_key: str,
        user_context: Optional[str] = None
    ):
        """
        Process video in background
        """
        job = self.jobs.get(job_id)
        if not job:
            return
        
        try:
            job.status = "processing"
            job.message = "Processing video..."
            job.progress = 10
            
            # Get output directory
            output_dir = storage.get_output_dir(job_id)
            
            # Run the pipeline (this is synchronous, so run in executor)
            job.message = "Extracting frames and generating documentation..."
            job.progress = 30
            
            loop = asyncio.get_event_loop()
            metadata = await loop.run_in_executor(
                None,
                process_video,
                str(video_path),
                str(output_dir),
                user_context,
                openai_api_key  # Pass the API key
            )
            
            job.progress = 70
            job.message = "Converting to PDF..."
            
            # Find the generated markdown file
            # process_video creates output_dir / video_stem / user_documentation.md
            video_stem = video_path.stem
            doc_path = output_dir / video_stem / "user_documentation.md"
            frames_dir = output_dir / video_stem / "frames"
            
            if not doc_path.exists():
                raise FileNotFoundError(f"Documentation not generated at {doc_path}")
            
            # Convert to PDF with timeout protection - FAST VERSION
            pdf_path = output_dir / "documentation.pdf"
            try:
                # Set a much shorter timeout for FAST PDF generation (30 seconds max)
                await asyncio.wait_for(
                    loop.run_in_executor(
                        None,
                        convert_markdown_to_pdf,
                        doc_path,
                        pdf_path,
                        frames_dir
                    ),
                    timeout=30.0  # 30 second timeout for FAST PDF
                )
            except asyncio.TimeoutError:
                raise Exception("FAST PDF generation timed out after 30 seconds")
            
            job.progress = 100
            job.status = "completed"
            job.message = "Documentation generated successfully!"
            job.pdf_ready = True
            job.completed_at = datetime.now()
            
            # Schedule cleanup after 5 minutes
            asyncio.create_task(self._schedule_cleanup(job_id, delay_minutes=5))
            
        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            job.message = f"Processing failed: {str(e)}"
            job.completed_at = datetime.now()
            print(f"Job {job_id} failed:")
            traceback.print_exc()
            
            # Schedule cleanup after 2 minutes even on failure
            asyncio.create_task(self._schedule_cleanup(job_id, delay_minutes=2))
    
    async def _schedule_cleanup(self, job_id: str, delay_minutes: int = 5):
        """Schedule cleanup of job files after delay"""
        try:
            await asyncio.sleep(delay_minutes * 60)  # Convert minutes to seconds
            storage.cleanup_job(job_id)
            print(f"[CLEANUP] Cleaned up files for job {job_id}")
            
            # Remove job from memory after cleanup
            if job_id in self.jobs:
                del self.jobs[job_id]
                
        except Exception as e:
            print(f"[CLEANUP ERROR] Failed to cleanup job {job_id}: {e}")


# Singleton instance
job_manager = JobManager()
