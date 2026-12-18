import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "integration.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"
    os.environ["STORAGE_DIR"] = str(tmp_path / "storage")
    os.environ["JWT_SECRET"] = "test-jwt-secret-key-at-least-32-bytes-long!"

    from app.core import config
    from app.database import session
    from app.main import app

    config.settings = config.Settings(
        database_url=os.environ["DATABASE_URL"],
        storage_dir=os.environ["STORAGE_DIR"],
        jwt_secret=os.environ["JWT_SECRET"],
    )
    session.engine = session.create_engine(
        os.environ["DATABASE_URL"], connect_args={"check_same_thread": False}
    )
    session.SessionLocal = session.sessionmaker(
        bind=session.engine, autocommit=False, autoflush=False
    )
    session.Base.metadata.create_all(bind=session.engine)

    with TestClient(app) as c:
        yield c


def auth_headers(client: TestClient, email: str = "dev@loglens.io") -> dict[str, str]:
    res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
