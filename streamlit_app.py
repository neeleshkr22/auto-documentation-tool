"""
Simple Streamlit Frontend for Video Documentation Generator
Clean, minimal design with no gradients
"""
import streamlit as st
import requests
import time
from pathlib import Path
import os

# Page config
st.set_page_config(
    page_title="Video Documentation Generator",
    page_icon="🎥",
    layout="centered"
)

# Custom CSS for dark mode
st.markdown("""
<style>
    /* Dark mode theme */
    .stApp {
        background-color: #0e1117;
        color: #ffffff;
    }
    
    /* Headers */
    .main-header {
        color: #ffffff;
        font-size: 2.5rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        color: #b0b0b0;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    
    /* All text elements */
    .stMarkdown, .stText, p, span, div {
        color: #ffffff !important;
    }
    
    /* Input labels */
    label, .stTextInput label, .stFileUploader label, .stTextArea label {
        color: #ffffff !important;
    }
    
    /* Text inputs */
    .stTextInput input, .stTextArea textarea {
        background-color: #1e1e1e !important;
        color: #ffffff !important;
        border: 1px solid #404040 !important;
    }
    
    /* File uploader */
    .stFileUploader {
        background-color: #1e1e1e !important;
        border: 1px solid #404040 !important;
    }
    
    /* Status boxes */
    .status-box {
        padding: 1rem;
        border-radius: 8px;
        border: 1px solid #404040;
        background-color: #1e1e1e;
        margin: 1rem 0;
        color: #ffffff;
    }
    .success-box {
        background-color: #1b4332;
        border-color: #4caf50;
        color: #a7f3d0;
    }
    .error-box {
        background-color: #4a1616;
        border-color: #f44336;
        color: #fca5a5;
    }
    .info-box {
        background-color: #1e3a5f;
        border-color: #2196f3;
        color: #93c5fd;
    }
    
    /* Buttons */
    .stButton button {
        background-color: #2563eb !important;
        color: #ffffff !important;
        border: none !important;
    }
    .stButton button:hover {
        background-color: #1d4ed8 !important;
    }
    
    /* Download buttons */
    .stDownloadButton button {
        background-color: #059669 !important;
        color: #ffffff !important;
    }
    .stDownloadButton button:hover {
        background-color: #047857 !important;
    }
    
    /* Expander */
    .streamlit-expanderHeader {
        background-color: #1e1e1e !important;
        color: #ffffff !important;
    }
    
    /* Progress bar */
    .stProgress > div > div {
        background-color: #2563eb !important;
    }
    
    /* Captions */
    .caption {
        color: #b0b0b0 !important;
    }
    
    /* Dividers */
    hr {
        border-color: #404040 !important;
    }
</style>
""", unsafe_allow_html=True)

# API endpoint
API_URL = os.getenv("API_URL", "http://localhost:8000")

# Header
st.markdown('<div class="main-header">🎥 Video Documentation Generator</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Generate professional user documentation from screen recordings using AI</div>', unsafe_allow_html=True)

# Instructions
with st.expander("ℹ️ How to use", expanded=False):
    st.markdown("""
    **Steps:**
    1. Get your OpenAI API key from [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
    2. Upload your screen recording video (MP4, MOV, AVI, etc.)
    3. Optionally provide context about the video
    4. Click "Generate Documentation"
    5. Wait for processing (usually 2-5 minutes)
    6. Download your PDF documentation
    
    **Note:** Your API key is only used for processing and is not stored anywhere.
    """)

st.markdown("---")

# Input section
st.subheader("📝 Configuration")

# API Key input
api_key = st.text_input(
    "OpenAI API Key",
    type="password",
    placeholder="sk-...",
    help="Your OpenAI API key (starts with sk-). Not stored, only used for processing."
)

# Video upload
uploaded_file = st.file_uploader(
    "Upload Video",
    type=["mp4", "mov", "avi", "mkv", "webm"],
    help="Select your screen recording video file"
)

# Optional context
user_context = st.text_area(
    "Context (Optional)",
    placeholder="e.g., Tutorial for creating forms in Joget DX",
    help="Provide additional context to help the AI understand your video better",
    height=100
)

st.markdown("---")

# Generate button
if st.button("🚀 Generate Documentation", type="primary", disabled=not (api_key and uploaded_file)):
    if not api_key.startswith("sk-"):
        st.error("❌ Invalid API key format. Key should start with 'sk-'")
    else:
        # Upload video
        with st.spinner("📤 Uploading video..."):
            try:
                files = {"video": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                data = {
                    "openai_api_key": api_key,
                }
                if user_context:
                    data["user_context"] = user_context
                
                # Increased timeout for large files
                response = requests.post(f"{API_URL}/upload", files=files, data=data, timeout=60)
                response.raise_for_status()
                
                result = response.json()
                job_id = result["job_id"]
                
                st.success(f"✅ Video uploaded! Job ID: `{job_id}`")
                
                # Store job_id in session state
                st.session_state["job_id"] = job_id
                st.session_state["uploaded_filename"] = uploaded_file.name
                
            except Exception as e:
                st.error(f"❌ Upload failed: {str(e)}")
                st.stop()
        
        # Poll for status
        st.markdown("---")
        st.subheader("⏳ Processing Status")
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        while True:
            try:
                status_response = requests.get(f"{API_URL}/status/{job_id}", timeout=10)
                status_response.raise_for_status()
                status_data = status_response.json()
                
                status = status_data["status"]
                progress = status_data.get("progress", 0)
                message = status_data.get("message", "")
                
                progress_bar.progress(progress / 100)
                
                if status == "processing":
                    status_text.markdown(f'<div class="status-box info-box">🔄 {message}</div>', unsafe_allow_html=True)
                elif status == "completed":
                    status_text.markdown(f'<div class="status-box success-box">✅ {message}</div>', unsafe_allow_html=True)
                    progress_bar.progress(100)
                    break
                elif status == "failed":
                    error_msg = status_data.get("error", "Unknown error")
                    status_text.markdown(f'<div class="status-box error-box">❌ Processing failed: {error_msg}</div>', unsafe_allow_html=True)
                    st.stop()
                
                time.sleep(2)  # Poll every 2 seconds
                
            except Exception as e:
                st.error(f"❌ Error checking status: {str(e)}")
                st.stop()
        
        # Download options
        st.markdown("---")
        st.subheader("📥 Download Documentation")
        
        st.success("🎉 Documentation generated successfully! Choose your format:")
        
        col1, col2, col3 = st.columns(3)
        
        # Pre-fetch all download data to avoid button disappearing
        try:
            pdf_url = f"{API_URL}/download/{job_id}?format=pdf"
            pdf_response = requests.get(pdf_url)
            pdf_response.raise_for_status()
            pdf_data = pdf_response.content
        except Exception as e:
            pdf_data = None
            pdf_error = str(e)
            
        try:
            md_url = f"{API_URL}/download/{job_id}?format=markdown"
            md_response = requests.get(md_url, timeout=30)
            md_response.raise_for_status()
            md_data = md_response.content
        except Exception as e:
            md_data = None
            md_error = str(e)
            
        try:
            zip_url = f"{API_URL}/download/{job_id}?format=zip"
            zip_response = requests.get(zip_url, timeout=30)
            zip_response.raise_for_status()
            zip_data = zip_response.content
        except Exception as e:
            zip_data = None
            zip_error = str(e)
        
        # PDF Download
        with col1:
            if pdf_data:
                st.download_button(
                    label="📄 PDF",
                    data=pdf_data,
                    file_name="documentation.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key=f"pdf_{job_id}"
                )
                st.caption("Professional PDF with embedded images")
            else:
                st.error(f"PDF error: {pdf_error}")
        
        # Markdown Download
        with col2:
            if md_data:
                st.download_button(
                    label="📝 Markdown",
                    data=md_data,
                    file_name="user_documentation.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key=f"md_{job_id}"
                )
                st.caption("Original markdown file")
            else:
                st.error(f"Markdown error: {md_error}")
        
        # ZIP Download (Markdown + Images)
        with col3:
            if zip_data:
                st.download_button(
                    label="📦 ZIP",
                    data=zip_data,
                    file_name="documentation.zip",
                    mime="application/zip",
                    use_container_width=True,
                    key=f"zip_{job_id}"
                )
                st.caption("Markdown + all images")
            else:
                st.error(f"ZIP error: {zip_error}")
        
        st.markdown("---")
        
        # Cleanup option
        if st.button("🗑️ Clean up server files", use_container_width=False):
            try:
                cleanup_response = requests.delete(f"{API_URL}/cleanup/{job_id}")
                cleanup_response.raise_for_status()
                st.success("✅ Server files cleaned up!")
            except Exception as e:
                st.warning(f"⚠️ Cleanup failed: {str(e)}")

# Footer
st.markdown("---")
st.markdown(
    '<div style="text-align: center; color: #7f8c8d; font-size: 0.9rem;">'
    'Auto Documentation Tool'
    '</div>',
    unsafe_allow_html=True
)
