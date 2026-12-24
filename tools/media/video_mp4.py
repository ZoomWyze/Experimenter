"""Encode numbered JPEG frames as a broadly compatible H.264 MP4.

Usage: python3 video_mp4.py <frames_dir> <out.mp4> [fps]

The encoder uses a system ``ffmpeg`` when available and falls back to the
binary bundled by ``imageio-ffmpeg``.  Frames are symlinked into a temporary
zero-based sequence so occasional missing captures do not truncate a video.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_ffmpeg() -> str:
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise SystemExit(
            "ffmpeg is required for MP4 output; run 'make media-deps' "
            "or install ffmpeg on the host"
        ) from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def encode(frames_dir: str, out_path: str, fps: int = 10) -> None:
    source = Path(frames_dir)
    frames = sorted(source.glob("*.jpg"))
    if not frames:
        raise SystemExit(f"no .jpg frames in {source}")
    if fps <= 0:
        raise SystemExit(f"fps must be positive, got {fps}")

    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = find_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="phybench-video-") as temp_dir:
        sequence = Path(temp_dir)
        for index, frame in enumerate(frames):
            (sequence / f"{index:07d}.jpg").symlink_to(frame.resolve())
        command = [
            ffmpeg,
            "-y",
            "-v",
            "warning",
            "-framerate",
            str(fps),
            "-i",
            str(sequence / "%07d.jpg"),
            "-vf",
            "scale=in_range=full:out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-color_range",
            "tv",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
            str(output),
        ]
        subprocess.run(command, check=True)

    if not output.is_file() or output.stat().st_size == 0:
        raise SystemExit(f"ffmpeg did not produce {output}")
    subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(output), "-f", "null", "-"],
        check=True,
    )
    print(
        f"wrote {output}: {len(frames)} frames at {fps} fps, "
        f"{output.stat().st_size / 1e6:.1f} MB"
    )


if __name__ == "__main__":
    encode(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 10)
