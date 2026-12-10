"""Screen capture of one browser page, in real time, and its MP4 (no cuts, no speed change)."""

import base64
import subprocess
from pathlib import Path
from typing import Any

W, H, FPS = 1920, 1080, 30


class Recorder:
    """Chrome sends a JPEG each time the page repaints; the frame times become the video times."""

    def __init__(self, cdp: Any, folder: Path) -> None:
        self.cdp, self.folder = cdp, folder
        self.frames: list[tuple[Path, float]] = []
        self.on = False
        folder.mkdir(parents=True)
        cdp.on("Page.screencastFrame", self._frame)

    def _frame(self, e: dict[str, Any]) -> None:
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
        except Exception:
            return  # the page or browser is already closing
        if self.on:
            path = self.folder / f"{len(self.frames):05}.jpg"
            path.write_bytes(base64.b64decode(e["data"]))
            self.frames.append((path, float(e["metadata"]["timestamp"])))

    def start(self) -> None:
        self.on = True
        options = {"format": "jpeg", "quality": 92, "maxWidth": W, "maxHeight": H}
        self.cdp.send("Page.startScreencast", options)

    def stop(self) -> None:
        self.on = False
        self.cdp.send("Page.stopScreencast")

    def encode(self, out: Path, seconds: float) -> float:
        """Write the MP4; `seconds` is the wall-clock length. Returns the video length."""
        import imageio_ffmpeg

        if len(self.frames) < 10:
            raise RuntimeError(f"only {len(self.frames)} frames captured")
        times = [t for _, t in self.frames]
        ends = [*times[1:], times[0] + seconds]
        lines = []
        for (path, t), end in zip(self.frames, ends, strict=True):
            lines += [f"file '{path.as_posix()}'", f"duration {max(end - t, 0.001):.4f}"]
        lines.append(f"file '{self.frames[-1][0].as_posix()}'")
        listing = self.folder / "frames.txt"
        listing.write_text("\n".join(lines), "utf-8")
        fit = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2"
        subprocess.run(  # noqa: S603
            [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "concat",
             "-safe", "0", "-i", str(listing), "-vf", f"{fit},fps={FPS},format=yuv420p",
             "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-t", f"{seconds:.3f}",
             "-movflags", "+faststart", str(out)],
            check=True,
        )  # fmt: skip
        _, length = imageio_ffmpeg.count_frames_and_secs(str(out))
        return float(length)
