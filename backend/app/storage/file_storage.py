from pathlib import Path
import uuid
from app.core import config


def save_investigation_file(
    investigation_id: str, filename: str, content: bytes
) -> str:
    safe_name = Path(filename).name
    target_dir = Path(config.settings.storage_dir) / "investigations" / investigation_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    if target_path.exists():
        stem = Path(safe_name).stem
        suffix = Path(safe_name).suffix
        target_path = target_dir / f"{stem}_{uuid.uuid4().hex[:8]}{suffix}"
    target_path.write_bytes(content)
    return str(target_path)
