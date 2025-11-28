"""
File storage and management utilities
"""
import shutil
import zipfile
from pathlib import Path
from typing import Optional
import uuid


class StorageManager:
    """Manages temporary file storage for uploads and outputs"""
    
    def __init__(self, base_dir: str = "temp_storage"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        self.uploads_dir = self.base_dir / "uploads"
        self.outputs_dir = self.base_dir / "outputs"
        self.uploads_dir.mkdir(exist_ok=True)
        self.outputs_dir.mkdir(exist_ok=True)
    
    def save_upload(self, file_content: bytes, original_filename: str) -> tuple[str, Path]:
        """
        Save uploaded video file
        Returns: (job_id, file_path)
        """
        job_id = str(uuid.uuid4())
        job_dir = self.uploads_dir / job_id
        job_dir.mkdir(exist_ok=True)
        
        # Preserve original extension
        ext = Path(original_filename).suffix
        file_path = job_dir / f"video{ext}"
        
        file_path.write_bytes(file_content)
        return job_id, file_path
    
    def get_output_dir(self, job_id: str) -> Path:
        """Get output directory for a job"""
        output_dir = self.outputs_dir / job_id
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir
    
    def get_pdf_path(self, job_id: str) -> Optional[Path]:
        """Get PDF path if it exists"""
        pdf_path = self.outputs_dir / job_id / "documentation.pdf"
        return pdf_path if pdf_path.exists() else None
    
    def get_markdown_path(self, job_id: str) -> Optional[Path]:
        """Get markdown documentation path if it exists"""
        output_dir = self.outputs_dir / job_id
        # The markdown is in video_stem/user_documentation.md
        for subdir in output_dir.iterdir():
            if subdir.is_dir():
                md_path = subdir / "user_documentation.md"
                if md_path.exists():
                    return md_path
        return None
    
    def get_images_dir(self, job_id: str) -> Optional[Path]:
        """Get directory containing documentation images"""
        output_dir = self.outputs_dir / job_id
        for subdir in output_dir.iterdir():
            if subdir.is_dir():
                img_dir = subdir / "documentation_images"
                if img_dir.exists() and img_dir.is_dir():
                    return img_dir
        return None
    
    def cleanup_job(self, job_id: str):
        """Clean up all files for a job"""
        upload_dir = self.uploads_dir / job_id
        output_dir = self.outputs_dir / job_id
        
        if upload_dir.exists():
            shutil.rmtree(upload_dir)
        if output_dir.exists():
            shutil.rmtree(output_dir)
    
    def create_download_zip(self, job_id: str) -> Optional[Path]:
        """
        Create a ZIP file with PDF and images
        Returns: Path to ZIP file or None if PDF doesn't exist
        """
        output_dir = self.outputs_dir / job_id
        pdf_path = self.get_pdf_path(job_id)
        
        if not pdf_path or not pdf_path.exists():
            return None
        
        zip_path = self.outputs_dir / job_id / "documentation.zip"
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add PDF
            zipf.write(pdf_path, "documentation.pdf")
            
            # Add all images from frames directory if it exists
            frames_dir = output_dir / Path(pdf_path.parent.name) / "frames"
            if frames_dir.exists():
                for img_file in frames_dir.glob("*.png"):
                    zipf.write(img_file, f"images/{img_file.name}")
        
        return zip_path


# Singleton instance
storage = StorageManager()
