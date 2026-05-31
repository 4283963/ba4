import os
from pathlib import Path

class Config:
    def __init__(self):
        base_dir = Path(__file__).resolve().parent.parent.parent

        self.server_port = int(os.getenv("PYTHON_PORT", "8081"))
        self.upload_dir = Path(os.getenv("UPLOAD_DIR", base_dir / "shared" / "uploads"))
        self.result_dir = Path(os.getenv("RESULT_DIR", base_dir / "shared" / "results"))
        self.go_callback_url = os.getenv("GO_CALLBACK_URL", "http://localhost:8080/api/task/callback")

        self.sample_interval_mm = float(os.getenv("SAMPLE_INTERVAL_MM", "25"))
        self.sample_interval_m = self.sample_interval_mm / 1000.0

        self.bump_window_size = int(os.getenv("BUMP_WINDOW_SIZE", "100"))
        self.bump_threshold_std = float(os.getenv("BUMP_THRESHOLD_STD", "3.0"))
        self.max_bump_points = int(os.getenv("MAX_BUMP_POINTS", "50"))

        self.chunk_size = int(os.getenv("CHUNK_SIZE", "1000000"))
        self.enable_progress = True

    def ensure_dirs(self):
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.result_dir.mkdir(parents=True, exist_ok=True)

config = Config()
