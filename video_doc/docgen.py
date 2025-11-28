from pathlib import Path
from typing import List, Dict
from PIL import Image

from .types import ChapterInfo
from .settings import get_settings
from .llm_client import openai_client


def generate_documentation_with_images(metadata: Dict,
                                       chapters: List[ChapterInfo],
                                       output_dir: Path) -> str:
    print("📚 Generating final documentation with images...")
    s = get_settings()
    client = openai_client()

    doc_title = metadata.get("doc_title") or Path(metadata["video"]).stem
    intro_text = (metadata.get("intro_text") or "").strip()
    user_context = (metadata.get("user_context") or "").strip()


    # Build summaries for context
    chapter_summaries = []
    for ch in chapters:
        chapter_summaries.append(
            f"### Step {ch['index']}: {ch['title']}\n"
            f"Time: {ch['start_time']:.1f}s - {ch['end_time']:.1f}s\n"
            f"Summary: {ch.get('analysis_summary', '')}\n"
        )

    base_system = (
        "You are a technical documentation specialist. "
        "Given a transcript and chapter-level analyses, "
        "write ONLY the following sections in Markdown:\n\n"
        "## Important Notes and Tips\n"
        "## Summary/Conclusion\n\n"
        "STYLE:\n"
        "- Under Important Notes and Tips, write 3–5 bullet points.\n"
        "- Each bullet is a short, bite-sized sentence (max ~20 words).\n"
        "- Do not include a title or an Overview section; those are already provided.\n"
    )

    if user_context:
        system_content = (
            f"{user_context}\n\n"
            "You are preparing user documentation. If details in the transcript or chapter summaries "
            "conflict with this context, treat the user-provided context as ground truth.\n\n"
            + base_system
        )
    else:
        system_content = base_system

    messages = [
        {
            "role": "system",
            "content": system_content,
        },
        {
            "role": "user",
            "content": (
                f"Document title: {doc_title}\n"
                f"Overview/Introduction:\n{intro_text}\n\n"
                f"Full transcript:\n{metadata['transcription'].get('text', '')}\n\n"
                "Step/Chapter summaries:\n\n"
                + "\n\n".join(chapter_summaries)
            ),
        },
    ]


    resp = client.chat.completions.create(
        model=s.gpt_model,
        messages=messages,
        temperature=0.4,
        max_tokens=2000,
    )

    notes_and_summary = (resp.choices[0].message.content or "").strip()

    # Build the Step-by-step section from chapters (using the per-chapter step_text with placeholders)
    step_section_parts = ["## Step-by-step procedures\n"]
    for ch in chapters:
        step_section_parts.append(f"\n### Step {ch['index']}: {ch['title']}\n")
        step_text = ch.get("step_text") or ""
        step_section_parts.append(step_text.strip() + "\n\n")
    step_section = "\n".join(step_section_parts).strip()

    # Compose full document:
    # Title
    # Overview
    # Step-by-step
    # Important Notes and Tips + Summary/Conclusion
    full_doc = (
        f"# {doc_title}\n\n"
        "## Overview/Introduction\n"
        f"{intro_text}\n\n"
        f"{step_section}\n\n"
        f"{notes_and_summary}"
    )

    frame_timestamps: Dict[str, str] = {}
    for fr in metadata.get("frames", []):
        # Prefer nice formatted timestamp if available, otherwise fall back to raw seconds
        ts = fr.get("timestamp_formatted")
        if not ts and "timestamp" in fr:
            ts = f"{fr['timestamp']:.1f}s"
        frame_timestamps[fr["filename"]] = ts or ""

    return embed_images_in_documentation(full_doc, chapters, output_dir, frame_timestamps)





def embed_images_in_documentation(documentation: str,
                                  chapters: List[ChapterInfo],
                                  output_dir: Path,
                                  frame_timestamps: Dict[str, str] | None = None) -> str:
    images_dir = output_dir / "documentation_images"
    images_dir.mkdir(exist_ok=True)
    frames_dir = output_dir / "frames"

    if frame_timestamps is None:
        frame_timestamps = {}


    # Map original frame filename -> (saved image name, figure_number, caption, timestamp)
    saved_map: Dict[str, tuple[str, int, str, str]] = {}

    figure_counter = 1

    # Copy/resave chosen frames into documentation_images/
    for ch in chapters:
        frame_captions = ch.get("frame_captions", {}) or {}
        for fname in ch.get("chosen_frames", []):
            if fname in saved_map:
                continue

            src = frames_dir / fname
            if not src.exists():
                print(f"⚠️ Frame file not found for embedding: {src}")
                continue

            dest_name = f"ch{ch['index']:02d}_{fname}"
            dest = images_dir / dest_name
            Image.open(src).save(dest, "PNG", optimize=True)

            caption = (frame_captions.get(fname) or "").strip()
            if not caption:
                caption = "Screenshot of the interface."

            ts = (frame_timestamps.get(fname) or "").strip()

            saved_map[fname] = (dest_name, figure_counter, caption, ts)
            figure_counter += 1

    # Replace {filename} placeholders with markdown image + caption
    for original, (dest_name, fig_no, caption, ts) in saved_map.items():
        placeholder = "{" + original + "}"

        # 1) PUNCTUATION FIX:
        # If we have " ... {frame}.", move the period before the placeholder:
        # " ... {frame}." -> " ... . {frame}"
        documentation = documentation.replace(f" {placeholder}.", f". {placeholder}")

        # 2) Build markdown image and caption
        img_md = f"![{original}](documentation_images/{dest_name})"

        if ts:
            caption_line = f"Figure {fig_no} ({ts}): *{caption}*".strip()
        else:
            caption_line = f"Figure {fig_no}: *{caption}*".strip()

        # 3) Newlines:
        # - blank line before the image (so it visually separates from the step text)
        # - caption on its own line
        # - blank line after caption
        replacement = f"\n{img_md}\n{caption_line}\n\n"

        documentation = documentation.replace(placeholder, replacement)

    return documentation

