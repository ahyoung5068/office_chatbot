"""전용 서버를 새 프로세스에서 검사한다. 유료 호출과 OAuth를 사용하지 않는다."""
import os
from pathlib import Path
import subprocess
import sys


def test_openai_server_isolation(tmp_path):
    # 앱 전역 설정은 최초 import 때 고정된다. 일반 서버 환경과 섞이지 않게 한다.
    env = dict(os.environ, GMAIL_ADAPTER="oauth", AI_PROVIDER="disabled", AI_API_KEY="fake-key",
               AI_MODEL="test", GMAIL_ACCOUNT="outside@example.invalid", PYTHON_DOTENV_DISABLED="1")
    subprocess.run([sys.executable, "-B", "-c", CHECK, str(tmp_path)], env=env,
                   cwd=Path(__file__).resolve().parents[1], timeout=30, check=True)


CHECK = """
from pathlib import Path
import sys
from unittest.mock import patch
from fastapi.testclient import TestClient
from verify_openai import isolated_app

app = isolated_app(Path(sys.argv[1]))
from app.services.workflow import workflow_service as svc
from app.integrations.demo_inbox import DemoInbox
assert isinstance(svc.gateway, DemoInbox) and svc.gateway is svc.delivery.gateway
assert not svc.config.gmail_enabled and svc.config.contact_email == 'contact@example.invalid'
assert svc.config.ai_provider == 'openai'
origin = 'http://127.0.0.1:8076'
with patch('app.integrations.ai.AiGateway.generate', side_effect=AssertionError) as generate:
    with TestClient(app, base_url=origin) as client:
        for path in ['/', '/api/health', '/api/templates']:
            assert client.get(path).status_code == 200
        r = client.get('/api/mail/connection')
        assert r.headers['X-Office-OpenAI-Test'] == '1'
        assert not r.json()['connected'] and not r.json()['capabilities']
        assert client.post('/api/requests', json={'text':'test'}).status_code == 403
        assert client.post('/api/requests', headers={'Origin':origin}, json={'text':' '}).status_code == 422
    generate.assert_not_called()
"""
