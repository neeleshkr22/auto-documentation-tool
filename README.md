# Auto Documentation Tool

Generate polished, step-by-step user documentation from screen-recording videos with OpenAI, FFmpeg, FastAPI, and Streamlit.

The tool extracts relevant video frames, transcribes the spoken audio, identifies the main chapters, analyzes each chapter visually and textually, and produces a Markdown guide plus an image-rich PDF.

## What It Produces

For each processed video, the application generates:

- A human-readable document title and overview
- A step-by-step procedure organized into chapters
- Screenshots selected at visually meaningful moments
- Captions and timestamps for selected screenshots
- 3–5 important notes or tips
- A summary/conclusion
- A Markdown document
- A PDF document with embedded screenshots
- Optional ZIP download containing Markdown and screenshots
- Processing metadata in JSON format

Example output structure:

```text
temp_storage/
└── outputs/
    └── <job-id>/
        ├── documentation.pdf
        └── <video-name>/
            ├── audio.wav
            ├── metadata.json
            ├── user_documentation.md
            ├── frames/
            │   └── frame_0000.png
            └── documentation_images/
                └── ch01_frame_0000.png
```

## Features

- **Automatic frame extraction:** Uses FFmpeg scene detection and adaptive frame sampling to capture UI changes.
- **Speech transcription:** Splits audio into configurable chunks and transcribes it with OpenAI Whisper-compatible transcription models.
- **Chapter detection:** Uses GPT to remove introductions/outros and divide the transcript into a focused ordered chapter list.
- **Transcript/frame alignment:** Associates transcript segments and timestamp ranges with the extracted frames.
- **AI-written procedures:** Generates numbered, UI-specific steps and chooses only relevant screenshots for each chapter.
- **Context-aware output:** Accepts optional user context to override ambiguous or conflicting transcript information.
- **Multiple download formats:** PDF, Markdown, or a ZIP containing Markdown and screenshots.
- **Two interfaces:** A FastAPI service and a Streamlit web frontend.
- **CLI support:** Process videos directly from the terminal.
- **Automatic cleanup:** Completed job files are removed after five minutes; failed jobs are removed after two minutes.

## Architecture

```text
Streamlit frontend
       │
       │ HTTP
       ▼
FastAPI API ── Background job manager ── Temporary storage
       │
       ▼
Video documentation pipeline
       │
       ├── FFmpeg metadata and audio extraction
       ├── Scene detection and frame extraction
       ├── OpenAI audio transcription
       ├── GPT chapterization
       ├── Visual chapter analysis
       ├── Markdown assembly and image embedding
       └── ReportLab PDF generation
```

### Core Components

| Path | Responsibility |
|---|---|
| `streamlit_app.py` | Web interface for uploads, status polling, downloads, and cleanup |
| `api/app.py` | FastAPI routes for uploads, status, downloads, cleanup, and health checks |
| `api/jobs.py` | In-memory background job lifecycle and scheduled cleanup |
| `api/storage.py` | Upload/output directories, paths, and job cleanup |
| `api/schemas.py` | Pydantic request and response models |
| `api/pdf_generator_perfect.py` | Markdown-to-PDF converter used by the API |
| `video_doc/pipeline.py` | End-to-end orchestration of the processing pipeline |
| `video_doc/frames.py` | Video probing, scene detection, frame extraction, and deduplication |
| `video_doc/transcription.py` | Chunked OpenAI transcription |
| `video_doc/chapterizer.py` | Transcript chapter creation and timestamp alignment |
| `video_doc/chapter_analysis.py` | Title, overview, procedure, screenshot, and caption generation |
| `video_doc/docgen.py` | Final Markdown assembly and image embedding |
| `video_doc/settings.py` | Environment-backed application settings |
| `video_doc/llm_client.py` | OpenAI client and dynamic API-key handling |

## Requirements

- Python 3.12
- FFmpeg and `ffprobe`
- An OpenAI API key
- Internet access for OpenAI API calls

Python dependencies are declared in `requirements.txt`.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/neeleshkr22/auto-documentation-tool.git
cd auto-documentation-tool
```

### 2. Create a virtual environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

On Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install FFmpeg

Ubuntu/Debian:

```bash
sudo apt-get update
sudo apt-get install ffmpeg libsndfile1
```

macOS with Homebrew:

```bash
brew install ffmpeg libsndfile
```

Windows should install FFmpeg and ensure `ffmpeg` and `ffprobe` are available on `PATH`.

### 5. Configure environment variables

Copy the sample file:

```bash
cp .env.sample .env
```

Set at least:

```dotenv
OPENAI_API_KEY=sk-...
```

For web/API use, the frontend or API upload may provide a per-request key instead. The API does not persist that key.

## Configuration

| Variable | Default | Description |
|---|---:|---|
| `OPENAI_API_KEY` | empty | Default OpenAI API key for CLI/direct pipeline use |
| `WHISPER_MODEL` | `whisper-1` | OpenAI transcription model |
| `GPT_MODEL` | `gpt-4o` | Model used for chaptering and documentation |
| `TEMPERATURE` | `0.3` | Sampling temperature for GPT output |
| `MAX_FRAMES_PER_BATCH` | `10` | Configured frame batch size |
| `MAX_IMAGE_WIDTH` | `1920` | Maximum extracted frame width |
| `MAX_IMAGE_HEIGHT` | `1080` | Maximum extracted frame height |
| `JPEG_QUALITY` | `85` | Reserved image-quality setting |
| `MIN_FRAME_INTERVAL` | `2.0` | Minimum frame interval passed into extraction |
| `SCENE_THRESHOLD` | `0.3` | Configured scene threshold |
| `CHUNK_DURATION_SEC` | `120` | Audio chunk duration for transcription |
| `OUTPUT_ROOT` | `./processed_output` | CLI/direct pipeline output directory |

Actual frame extraction uses a scene-threshold of `0.4` with adaptive additional passes; `SCENE_THRESHOLD` is currently not passed directly by `extract_frames_sequenced`.

## Run the Streamlit and API Locally

Start the API:

```bash
uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload
```

Open the API documentation at:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

In a second terminal, start Streamlit:

```bash
streamlit run streamlit_app.py --server.port 8501 --server.address 0.0.0.0
```

Open `http://localhost:8501`.

Set `API_URL` if the frontend must call an API somewhere other than `http://localhost:8000`:

```bash
API_URL=http://localhost:8000 streamlit run streamlit_app.py
```

## Run with Docker Compose

The Compose configuration starts the FastAPI backend with source mounts and persistent storage:

```bash
docker compose up --build
```

The API is available at `http://localhost:8000`. Upload files are stored under `./temp_storage`.

To stop and remove the containers:

```bash
docker compose down
```

The Compose file only runs the API. Start the Streamlit frontend separately:

```bash
streamlit run streamlit_app.py
```

## Run the CLI

Basic usage:

```bash
python -m video_doc.cli /path/to/video.mp4
```

Add high-level context:

```bash
python -m video_doc.cli /path/to/video.mp4 --context "Employee onboarding guide for Acme Portal"
```

The CLI also accepts `-context`:

```bash
python -m video_doc.cli /path/to/video.mp4 -context "Tutorial for creating expense reports"
```

Set `OPENAI_API_KEY` in `.env` before running:

```dotenv
OPENAI_API_KEY=sk-...
```

CLI output is written beneath `OUTPUT_ROOT`, defaulting to `./processed_output/<video-stem>/`.

## API Reference

### Health check

```http
GET /health
```

```json
{
  "status": "healthy",
  "timestamp": "2026-11-29T12:00:00.000000",
  "version": "1.0.0"
}
```

### Upload a video

```http
POST /upload
Content-Type: multipart/form-data
```

Fields:

| Field | Required | Description |
|---|---:|---|
| `video` | Yes | MP4, MOV, AVI, MKV, WEBM, or FLV |
| `openai_api_key` | Yes | OpenAI key beginning with `sk-` |
| `user_context` | No | Domain or product context for the generated guide |

Example:

```bash
curl -X POST http://localhost:8000/upload \
  -F "video=@demo.mp4" \
  -F "openai_api_key=sk-..." \
  -F "user_context=Admin guide for creating a purchase request"
```

Response:

```json
{
  "job_id": "6e4d8f2a-...",
  "status": "pending",
  "message": "Video uploaded successfully. Processing started for: demo.mp4"
}
```

### Check processing status

```http
GET /status/{job_id}
```

Example:

```bash
curl http://localhost:8000/status/6e4d8f2a-...
```

Typical states:

- `pending`: The job is queued.
- `processing`: The pipeline or PDF converter is running.
- `completed`: The PDF and Markdown outputs are ready.
- `failed`: Processing failed and `error` contains the failure message.

### Download generated documentation

```http
GET /download/{job_id}?format=pdf
GET /download/{job_id}?format=markdown
GET /download/{job_id}?format=zip
```

Examples:

```bash
curl -OJ "http://localhost:8000/download/6e4d8f2a-...?format=pdf"
curl -OJ "http://localhost:8000/download/6e4d8f2a-...?format=markdown"
curl -OJ "http://localhost:8000/download/6e4d8f2a-...?format=zip"
```

### Clean up a job

```http
DELETE /cleanup/{job_id}
```

Example:

```bash
curl -X DELETE http://localhost:8000/cleanup/6e4d8f2a-...
```

## Processing Pipeline

1. **Validate and store the upload**
   - Assign a UUID job ID.
   - Save the video under `temp_storage/uploads/<job-id>/`.

2. **Probe the video**
   - Read duration, dimensions, FPS, codec, and bitrate with FFprobe.

3. **Extract audio**
   - Convert the video to mono 16 kHz PCM WAV audio.

4. **Extract candidate frames**
   - Use multiple FFmpeg scene-detection passes.
   - Add adaptive interval samples for short interactions.
   - Include the first and final video frames.

5. **Deduplicate and limit frames**
   - Generate perceptual signatures and remove consecutive black frames.
   - Limit the set to approximately 100 frames.

6. **Transcribe the audio**
   - Split audio into 120-second chunks by default.
   - Receive timestamped Whisper segments.

7. **Build chapters**
   - Ask GPT to split the exact transcript into ordered chapters.
   - Filter any chapter text that cannot be verified against the transcript.
   - Align chapters to transcript segment ranges and collected frames.

8. **Analyze chapters**
   - Send each chapter's transcript and screenshots to GPT.
   - Generate a summary, numbered steps, chosen frames, and frame captions.

9. **Generate final documentation**
   - Write the title and overview.
   - Embed selected frames in Markdown with figure numbers and timestamps.
   - Generate important notes and a conclusion.

10. **Create the PDF**
    - Convert the Markdown and embedded PNG files into A4 PDF output with ReportLab.

11. **Expose downloads and clean up**
    - Keep completed files for five minutes or two minutes after failure.
    - Allow manual cleanup through the API or Streamlit UI.

## Generated Metadata

Each direct pipeline run and API job writes `metadata.json` with fields such as:

- Source video path
- Duration and video metadata
- Full transcription text and segments
- Extracted frame count and frame details
- Generated chapter information
- Document title and introduction
- User-provided context
- Processing time
- Generation timestamp

## Security and Storage Notes

- API keys supplied by the web/API interface are passed directly to the pipeline and are not written to disk.
- Upload and output files are temporary; job cleanup is automatic.
- Jobs and status data are stored in memory. Restarting the API loses all job status information.
- The current CORS policy allows all origins and should be restricted for production.
- The application has no authentication or authorization layer.
- Uploaded videos and generated documentation may contain sensitive screen or personal data.
- Because processing is synchronous inside FastAPI background tasks and output is local filesystem storage, this setup is suitable for local or small deployments rather than horizontally scaled hosting.

## Deployment

Render configuration files are included:

- `render.yaml`: Docker FastAPI backend
- `render-frontend.yaml`: Streamlit frontend

Before deploying:

1. Deploy `video-doc-api` first.
2. Update `API_URL` in `render-frontend.yaml` to the backend URL.
3. Confirm the branch settings match your repository deployment branch.
4. Add appropriate secrets or environment variables to the Render service.
5. Review storage and cleanup behavior because Render's local filesystem is ephemeral.

The included Render backend configuration currently points to the `web-services` branch. Update it if your deployment branch differs.

## Troubleshooting

### `ffmpeg` or `ffprobe` not found

Verify the executable is installed and available on `PATH`:

```bash
ffmpeg -version
ffprobe -version
```

### OpenAI authentication errors

For CLI/direct use, confirm `OPENAI_API_KEY` is set in `.env`.

For API use, confirm the uploaded key:

- Is a valid OpenAI key
- Starts with `sk-`
- Is active and has transcription/chat model access

### No transcript or chapter output

Confirm that the video contains readable audio. Silent or extremely noisy recordings may require manual context or a different recording.

### PDF timed out

The API gives PDF generation 30 seconds. For very large documents or slow environments, adjust `_schedule_cleanup` or the `asyncio.wait_for` timeout in `api/jobs.py`.

### Uploaded video is rejected

Supported extensions are:

```text
.mp4 .mov .avi .mkv .webm .flv
```

The Streamlit uploader currently exposes MP4, MOV, AVI, MKV, and WEBM.

### API is running, but generated files disappear

Jobs are automatically cleaned up:

- Five minutes after successful completion
- Two minutes after failure

Download or copy generated files before cleanup runs.
