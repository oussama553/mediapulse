import os


class AppConfig:
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./mediapulse.db")
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", "8000"))

    AUDIO_UPLOAD_DIR = os.getenv("AUDIO_UPLOAD_DIR", "./data/tmp_uploads")
    LIVE_CHUNKS_DIR = os.getenv("LIVE_CHUNKS_DIR", "./data/live_chunks")

    CHUNK_SECONDS = int(os.getenv("CHUNK_SECONDS", "5"))
    LIVE_FINGERPRINT_TTL_SECONDS = int(os.getenv("LIVE_FINGERPRINT_TTL_SECONDS", "300"))
    SAMPLE_RATE = int(os.getenv("SAMPLE_RATE", "16000"))

    MATCH_CONFIDENCE_THRESHOLD = float(os.getenv("MATCH_CONFIDENCE_THRESHOLD", "0.70"))
    DUPLICATE_OOH_MINUTES = int(os.getenv("DUPLICATE_OOH_MINUTES", "15"))

    DEFAULT_DIWAN_FM_URL = os.getenv(
        "DEFAULT_DIWAN_FM_URL",
        "https://www.youtube.com/watch?v=HhgWlziuDP8",
    )

    YT_DLP_FORMAT = os.getenv("YT_DLP_FORMAT", "95")
    YT_DLP_JS_RUNTIME = os.getenv("YT_DLP_JS_RUNTIME", "node")
    YT_DLP_REMOTE_COMPONENTS = os.getenv(
        "YT_DLP_REMOTE_COMPONENTS",
        "ejs:github",
    )

    PEAK_HASH_N_FFT = int(os.getenv("PEAK_HASH_N_FFT", "2048"))
    PEAK_HASH_HOP_LENGTH = int(os.getenv("PEAK_HASH_HOP_LENGTH", "512"))
    PEAK_HASH_MIN_AMPLITUDE_DB = float(
        os.getenv("PEAK_HASH_MIN_AMPLITUDE_DB", "-45.0")
    )
    PEAK_HASH_NEIGHBORHOOD_FREQ = int(
        os.getenv("PEAK_HASH_NEIGHBORHOOD_FREQ", "20")
    )
    PEAK_HASH_NEIGHBORHOOD_TIME = int(
        os.getenv("PEAK_HASH_NEIGHBORHOOD_TIME", "20")
    )
    PEAK_HASH_TARGET_ZONE_SECONDS = float(
        os.getenv("PEAK_HASH_TARGET_ZONE_SECONDS", "3.0")
    )
    PEAK_HASH_TARGET_ZONE_FREQ_BINS = int(
        os.getenv("PEAK_HASH_TARGET_ZONE_FREQ_BINS", "60")
    )
    PEAK_HASH_FANOUT = int(os.getenv("PEAK_HASH_FANOUT", "6"))
    PEAK_HASH_MAX_PEAKS = int(os.getenv("PEAK_HASH_MAX_PEAKS", "200"))
    PEAK_HASH_FREQ_BIN = int(os.getenv("PEAK_HASH_FREQ_BIN", "2"))
    PEAK_HASH_TIME_BIN = float(os.getenv("PEAK_HASH_TIME_BIN", "0.1"))
    PEAK_HASH_MAX_PER_KEY = int(os.getenv("PEAK_HASH_MAX_PER_KEY", "200"))
    PEAK_HASH_MIN_VOTES = int(os.getenv("PEAK_HASH_MIN_VOTES", "12"))
    PEAK_HASH_MATCH_RATIO = float(os.getenv("PEAK_HASH_MATCH_RATIO", "0.15"))
