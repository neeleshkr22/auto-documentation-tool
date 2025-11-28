# shared typed containers (dataclasses / TypedDicts)

from typing import TypedDict, List, Tuple

class FrameInfo(TypedDict):
    index: int
    filename: str
    path: str
    timestamp: float
    timestamp_formatted: str
    size: Tuple[int, int]
    quality_score: float
    file_size: int

class TranscriptSegment(TypedDict):
    start: float
    end: float
    text: str

class TranscriptData(TypedDict):
    model: str
    duration_sec: float
    text: str
    segments: List[TranscriptSegment]

class ChapterInfo(TypedDict):
    index: int
    title: str
    text: str                    # chapter text from the transcript (intro/outro removed)
    start_time: float
    end_time: float
    segment_indices: List[int]   # indices of segments that belong to this chapter
    segments: str                # concatenated segment texts for this chapter
    frame_filenames: List[str]   # all frames in this chapter's time interval
    analysis_summary: str        # high-level summary of UI/actions in this chapter
    step_text: str               # step-by-step description with {frame_xxx.png} placeholders
    chosen_frames: List[str]     # subset of frame_filenames chosen as screenshots
    frame_captions: dict[str, str]  # NEW: filename -> short caption
