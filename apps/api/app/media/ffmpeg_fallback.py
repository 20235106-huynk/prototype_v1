import asyncio
import tempfile
from pathlib import Path


class FFmpegVideoAssembler:
    """Fallback video builder when the Remotion service is disabled or unreachable."""

    async def assemble(self, segments: list[tuple[bytes, bytes, str, float]]) -> bytes:
        """Mỗi đoạn gồm ảnh PNG, âm thanh, đuôi file âm thanh và số giây hiện slide."""
        if not segments:
            raise ValueError("Cannot assemble video without slide segments.")

        with tempfile.TemporaryDirectory(prefix="lecture_video_") as tmpdir:
            tmp = Path(tmpdir)
            segment_paths: list[Path] = []

            for idx, (png_bytes, audio_bytes, audio_ext, duration) in enumerate(segments, start=1):
                img_path = tmp / f"slide_{idx:03d}.png"
                aud_path = tmp / f"audio_{idx:03d}.{audio_ext}"
                seg_path = tmp / f"seg_{idx:03d}.mp4"

                img_path.write_bytes(png_bytes)
                aud_path.write_bytes(audio_bytes)

                await self._run_ffmpeg(
                    [
                        "-y",
                        "-loop",
                        "1",
                        "-i",
                        str(img_path),
                        "-i",
                        str(aud_path),
                        "-c:v",
                        "libx264",
                        "-tune",
                        "stillimage",
                        "-r",
                        "24",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "128k",
                        "-pix_fmt",
                        "yuv420p",
                        # Đệm lặng cho đủ thời lượng, để mốc chapters khớp như bản Remotion.
                        "-af",
                        "apad",
                        "-t",
                        str(duration),
                        str(seg_path),
                    ]
                )
                segment_paths.append(seg_path)

            concat_list = tmp / "concat.txt"
            concat_list.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in segment_paths),
                encoding="utf-8",
            )
            output_path = tmp / "lecture.mp4"

            # +faststart moves the MP4 moov atom to the front for instant browser playback
            await self._run_ffmpeg(
                [
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_list),
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(output_path),
                ]
            )
            return output_path.read_bytes()

    @staticmethod
    async def _run_ffmpeg(args: list[str]) -> None:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            tail = stderr.decode(errors="ignore")[-500:]
            raise RuntimeError(f"FFmpeg exited with code {proc.returncode}: {tail}")
