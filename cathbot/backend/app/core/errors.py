"""공개 가능한 메시지와 외부 연결 오류를 구분한다."""


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.message = message
        self.status_code = status_code


class ProviderError(Exception):
    """외부 통신·인증·응답 오류. 원문은 HTTP에 포함하지 않는다."""


def missing() -> AppError:
    return AppError("NOT_FOUND", "요청한 항목을 찾을 수 없습니다.", 404)


def conflict() -> AppError:
    return AppError("STATE_CONFLICT", "최신 요청과 초안 상태를 다시 확인해 주세요.", 409)
