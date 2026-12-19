"""로컬 요청과 등록 파일의 소유권을 SQLite에 보관한다."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from app.core.errors import conflict, missing
from app.models.contracts import RequestState


class StateRepository:
    def __init__(self, runtime_dir: Path):
        self.path = runtime_dir / "requests.sqlite3"

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS requests(
                id TEXT PRIMARY KEY, revision INTEGER NOT NULL, expires REAL, payload TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS artifacts(
                id TEXT PRIMARY KEY, owner TEXT REFERENCES requests(id) ON DELETE CASCADE)""")
            with db:
                yield db
        finally:
            db.close()

    def get(self, request_id: str) -> RequestState:
        with self.connection() as db:
            row = db.execute("SELECT payload FROM requests WHERE id=? AND (expires IS NULL OR expires>?)",
                             (request_id, datetime.now(timezone.utc).timestamp())).fetchone()
        if not row:
            raise missing()
        return RequestState.model_validate_json(row[0])

    def save(self, state: RequestState, expected_revision: int) -> None:
        # 발송 전에 unknown을 조건부로 저장한다. 변경 번호가 같은 작업 하나만 성공한다.
        new = state.model_copy(update={"revision": expected_revision + 1})
        expiry = new.expires_at.timestamp() if new.expires_at else None
        args = (new.revision, expiry, new.model_dump_json(by_alias=True), new.request_id)
        with self.connection() as db:
            if expected_revision == 0:
                db.execute("INSERT INTO requests(revision,expires,payload,id) VALUES (?,?,?,?)", args)
            else:
                changed = db.execute(
                    "UPDATE requests SET revision=?,expires=?,payload=? WHERE id=? AND revision=?",
                    (*args, expected_revision),
                )
                if changed.rowcount != 1:
                    raise conflict()
            for ref in new.artifacts:
                db.execute("INSERT OR IGNORE INTO artifacts VALUES (?,?)", (ref.artifact_id, new.request_id))
        state.revision = new.revision

    def artifact(self, artifact_id: str):
        with self.connection() as db:
            row = db.execute("SELECT owner FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
        if not row:
            raise missing()
        state = self.get(row[0])
        for ref in state.artifacts:
            if ref.artifact_id == artifact_id and ref.request_id == state.request_id:
                return ref
        raise missing()

    def expired(self, now: datetime):
        with self.connection() as db:
            rows = db.execute("SELECT payload FROM requests WHERE expires<=?", (now.timestamp(),)).fetchall()
        return [RequestState.model_validate_json(row[0]) for row in rows]

    @contextmanager
    def deleting_expired(self, state: RequestState, now: datetime):
        """두 정리 프로세스가 경쟁해도 최신 만료 건을 선점한 쪽만 파일을 지운다."""
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT 1 FROM requests WHERE id=? AND revision=? AND expires<=?",
                (state.request_id, state.revision, now.timestamp())).fetchone()
            if not current:
                yield False
                return
            registered = {row[0] for row in db.execute(
                "SELECT id FROM artifacts WHERE owner=?", (state.request_id,))}
            if registered != {ref.artifact_id for ref in state.artifacts}:
                raise ValueError("artifact ownership mismatch")
            yield True
            # 파일 삭제가 실패하면 요청과 파일 참조를 보존해 다음 주기에 재시도한다.
            db.execute("DELETE FROM requests WHERE id=?", (state.request_id,))
