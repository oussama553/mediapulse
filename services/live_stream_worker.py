import asyncio
import logging
import os
import subprocess
from datetime import datetime, timezone
from typing import Optional

from config import AppConfig
from services.audio_utils import capture_stream_chunk, cleanup_old_files
from services.fingerprint_service import FingerprintService
from services.redis_fingerprint_store import RedisFingerprintStore

_logger = logging.getLogger("mediapulse.live_worker")


class LiveStreamWorker:
    def __init__(
        self,
        channel_id: int,
        name: str,
        media_type: str,
        source_type: str,
        source_url: str,
        redis_store: RedisFingerprintStore,
    ):
        self.channel_id = channel_id
        self.name = name
        self.media_type = media_type
        self.source_type = source_type
        self.source_url = source_url
        self.redis_store = redis_store
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._fingerprint_service = FingerprintService()
        self._direct_audio_url: Optional[str] = None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _resolve_audio_url(self) -> Optional[str]:
        if self.source_type != "youtube":
            return self.source_url

        def run_command() -> str:
            result = subprocess.run(
                [
                    "yt-dlp",
                    "--js-runtimes",
                    AppConfig.YT_DLP_JS_RUNTIME,
                    "--remote-components",
                    AppConfig.YT_DLP_REMOTE_COMPONENTS,
                    "-f",
                    AppConfig.YT_DLP_FORMAT,
                    "-g",
                    self.source_url,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip().splitlines()[0]

        try:
            return await asyncio.to_thread(run_command)
        except Exception as exc:
            _logger.error("Failed to resolve YouTube audio URL: %s", exc)
            return None

    def _chunk_file_path(self, timestamp: datetime) -> str:
        safe_name = self.name.lower().replace(" ", "_")
        file_name = f"{safe_name}_{timestamp.strftime('%Y%m%d_%H%M%S')}.wav"
        return os.path.join(AppConfig.LIVE_CHUNKS_DIR, file_name)

    async def _run_loop(self) -> None:
        while self._running:
            try:
                if self.source_type == "youtube" and not self._direct_audio_url:
                    self._direct_audio_url = await self._resolve_audio_url()
                if self.source_type in {"hls", "direct_audio"}:
                    self._direct_audio_url = self.source_url

                if not self._direct_audio_url:
                    raise RuntimeError("Unable to resolve stream URL")

                timestamp = datetime.now(timezone.utc)
                chunk_file = self._chunk_file_path(timestamp)

                await asyncio.to_thread(
                    capture_stream_chunk,
                    self._direct_audio_url,
                    chunk_file,
                    AppConfig.CHUNK_SECONDS,
                )

                hashes = await asyncio.to_thread(
                    self._fingerprint_service.extract_peak_hashes,
                    chunk_file,
                )

                await self.redis_store.store_hashes(
                    channel_id=self.channel_id,
                    channel_name=self.name,
                    media_type=self.media_type,
                    timestamp=timestamp,
                    hashes=hashes,
                )

                status = {
                    "channel_id": self.channel_id,
                    "name": self.name,
                    "media_type": self.media_type,
                    "source_type": self.source_type,
                    "source_url": self.source_url,
                    "worker_running": True,
                    "recent_fingerprints": len(hashes),
                    "last_chunk_time": timestamp.isoformat().replace("+00:00", "Z"),
                    "last_error": None,
                    "active": True,
                }
                await self.redis_store.set_live_status(self.channel_id, status)

                cleanup_old_files(AppConfig.LIVE_CHUNKS_DIR, 3600)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                _logger.error("Live worker error (channel %s): %s", self.channel_id, exc)
                if self.source_type == "youtube":
                    self._direct_audio_url = None
                await self.redis_store.set_last_error(self.channel_id, str(exc))
                await asyncio.sleep(5)

        await self.redis_store.set_live_status(
            self.channel_id,
            {
                "channel_id": self.channel_id,
                "name": self.name,
                "media_type": self.media_type,
                "source_type": self.source_type,
                "source_url": self.source_url,
                "worker_running": False,
                "recent_fingerprints": 0,
                "last_chunk_time": None,
                "last_error": None,
                "active": True,
            },
        )
