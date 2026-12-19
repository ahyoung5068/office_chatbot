"""완료된 요청의 자료만 정리한다. 실패한 자료의 참조는 남겨 재시도한다."""
import asyncio
from datetime import datetime, timedelta, timezone
import logging
import sqlite3

from app.core.errors import AppError

logger = logging.getLogger(__name__)
RETENTION_PERIOD = timedelta(days=30)


class RetentionService:
    def __init__(self, store, reports):
        self.store = store
        self.reports = reports

    def cleanup_expired(self, now: datetime | None = None):
        now = now or datetime.now(timezone.utc)
        results = {"deleted_request_ids": [], "failed_request_ids": []}
        for state in self.store.expired(now):
            try:
                if (state.status != "succeeded" or not state.completed_at
                        or state.expires_at != state.completed_at + RETENTION_PERIOD
                        or any(ref.request_id != state.request_id for ref in state.artifacts)):
                    raise ValueError("invalid expiry or owner")
                paths = [self.reports.path(ref) for ref in state.artifacts]
                with self.store.deleting_expired(state, now) as claimed:
                    if not claimed:
                        continue
                    for path in paths:
                        path.unlink(missing_ok=True)
                results["deleted_request_ids"].append(state.request_id)
            except (AppError, OSError, ValueError, sqlite3.Error):
                results["failed_request_ids"].append(state.request_id)
        return results

    async def run(self):
        while True:
            try:
                result = await asyncio.to_thread(self.cleanup_expired)
                if result["failed_request_ids"]:
                    logger.error("만료 자료 삭제 실패 %d건", len(result["failed_request_ids"]))
                if result["deleted_request_ids"]:
                    logger.info("만료 자료 정리 완료 %d건", len(result["deleted_request_ids"]))
            except Exception:
                logger.error("만료 자료 정리를 완료하지 못했습니다.")
            await asyncio.sleep(1)


if __name__ == "__main__":
    import argparse
    from app.core.config import settings
    from app.repositories.state import StateRepository
    from app.services.reports import ReportService

    parser = argparse.ArgumentParser(description="웹 서버와 독립적으로 만료된 성공 요청만 정리합니다.")
    parser.add_argument("--watch", action="store_true", required=True, help="약 1초 간격으로 계속 정리")
    parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    service = RetentionService(StateRepository(settings.runtime_dir), ReportService(settings.reports_dir))
    logger.info("만료 정리 시작")
    try:
        asyncio.run(service.run())
    except KeyboardInterrupt:
        pass
