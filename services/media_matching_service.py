import asyncio
import os
from datetime import datetime
from typing import Dict, Optional, Tuple

from sqlalchemy.orm import Session

from config import AppConfig
from models import Channel, MediaDetection, User
from services.audio_utils import cleanup_file, convert_to_wav_16k_mono
from services.fingerprint_service import FingerprintService
from services.points_service import award_points
from services.redis_fingerprint_store import RedisFingerprintStore


class MediaMatchingService:
    def __init__(self, redis_store: RedisFingerprintStore):
        self.redis_store = redis_store
        self.fingerprint_service = FingerprintService()

    async def match_uploaded_audio(
        self, uploaded_file_path: str, user_id: int, db: Session
    ) -> Dict:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ValueError("User not found")

        converted_path = os.path.join(
            AppConfig.AUDIO_UPLOAD_DIR,
            f"converted_{user_id}_{int(datetime.utcnow().timestamp())}.wav",
        )

        try:
            await asyncio.to_thread(
                convert_to_wav_16k_mono, uploaded_file_path, converted_path
            )
            hashes = await asyncio.to_thread(
                self.fingerprint_service.extract_peak_hashes, converted_path
            )

            return await self.match_precomputed_hashes(hashes, user_id, db)
        finally:
            cleanup_file(uploaded_file_path)
            cleanup_file(converted_path)

    async def match_precomputed_hashes(
        self, hashes: list[Tuple[str, float]], user_id: int, db: Session
    ) -> Dict:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ValueError("User not found")

        hash_values = [hash_value for hash_value, _t1 in hashes]
        hash_entries = await self.redis_store.get_hash_entries(hash_values)

        best_votes = 0
        best_entry: Optional[Dict] = None
        vote_counts: Dict[Tuple[int, int], int] = {}
        for hash_value, query_time in hashes:
            entries = hash_entries.get(hash_value, [])
            for entry in entries:
                entry_time = datetime.fromisoformat(
                    entry["timestamp"].replace("Z", "+00:00")
                ).timestamp() + float(entry.get("anchor_time", 0.0))
                offset = entry_time - query_time
                offset_bin = int(round(offset / AppConfig.PEAK_HASH_TIME_BIN))
                key = (int(entry["channel_id"]), offset_bin)
                vote_counts[key] = vote_counts.get(key, 0) + 1
                if vote_counts[key] > best_votes:
                    best_votes = vote_counts[key]
                    best_entry = entry

        confidence = 0.0
        if hashes:
            confidence = best_votes / float(len(hashes))

        points_earned = 0
        points_earned += award_points(
            user_id, 10, "scan_attempt", "Scan attempt", db
        )

        if (
            best_entry
            and best_votes >= AppConfig.PEAK_HASH_MIN_VOTES
            and confidence >= AppConfig.PEAK_HASH_MATCH_RATIO
        ):
            channel = (
                db.query(Channel)
                .filter(Channel.id == best_entry.get("channel_id"))
                .first()
            )
            points_earned += award_points(
                user_id, 20, "scan_detected", "Valid detection", db
            )
            detection = MediaDetection(
                user_id=user_id,
                channel_id=best_entry.get("channel_id"),
                media_type=best_entry.get("media_type"),
                confidence=confidence,
                detected=True,
                matched_time=datetime.fromisoformat(
                    best_entry.get("timestamp").replace("Z", "+00:00")
                ),
            )
            db.add(detection)
            db.commit()
            return {
                "detected": True,
                "media_type": best_entry.get("media_type"),
                "channel": channel.name if channel else None,
                "confidence": confidence,
                "matched_time": best_entry.get("timestamp"),
                "points_earned": points_earned,
            }

        detection = MediaDetection(
            user_id=user_id,
            channel_id=None,
            media_type=None,
            confidence=0.0,
            detected=False,
        )
        db.add(detection)
        db.commit()
        return {
            "detected": False,
            "media_type": None,
            "channel": None,
            "confidence": 0.0,
            "matched_time": None,
            "points_earned": points_earned,
        }
