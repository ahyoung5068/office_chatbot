"""STEP 2. 모의 구조화 응답과 격리된 실제 SQLite·HTML 저장소를 사용한다."""
from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agents.calendar import CalendarAgent, SAMPLE
from app.agents.report import LABELS, ReportDraft
from app.core.config import settings
from app.integrations.ai import AiError, AiGateway
from app.main import app
from app.services.staffing import build_staffing_graph
from app.services.workflow import WorkflowService, workflow_service


client = TestClient(app, raise_server_exceptions=False)
DEMO = "시연팀 홍길동이고 2026년 12월 21일부터 22일까지 2일 연차신청서를 작성해줘."
FULL = DEMO + " 사유는 개인 일정."
FIELDS = dict(employee_name="홍길동", department="시연팀", start_date="2026-12-21",
              end_date="2026-12-22", requested_days="2", reason="개인 일정")


@pytest.fixture
def svc(tmp_path, monkeypatch):
    config = replace(settings, ai_provider="openai", reports_dir=tmp_path / "reports",
                     runtime_dir=tmp_path / "runtime", gmail_enabled=False,
                     contact_email="demo@example.invalid", gmail_account="demo@example.invalid")
    service = WorkflowService(config, gateway=Mock(spec=[]))
    monkeypatch.setattr(service.orchestrator, "gateway", None)
    monkeypatch.setattr(service.mail, "gateway", None)
    monkeypatch.setattr(workflow_service, "__dict__", service.__dict__)
    monkeypatch.setattr(service.policy.gateway, "generate", Mock(side_effect=AssertionError("policy")))
    monkeypatch.setattr(service.report.gateway, "generate", Mock(return_value=FIELDS.copy()))
    return service


def submit(text=FULL, **extra):
    return client.post("/api/requests", json={"text": text, **extra})


def reply(view, answer):
    return client.post(f"/api/requests/{view['request_id']}/responses", json={
        "action": "answer", "answer": answer, "expected_revision": view["revision"],
    })


def waiting(response, key):
    assert response.status_code == 200
    view = response.json()
    assert view["status"] == "waiting_input" and view["missing_fields"] == [key]
    assert not view["artifacts"] and not view["draft"]
    return view


def test_structured_contract_and_template(svc):
    gateway = svc.report.gateway
    assert isinstance(gateway, AiGateway) and gateway.output_type is ReportDraft
    schema = ReportDraft.model_json_schema()
    assert set(schema["required"]) == set(LABELS) and not schema["additionalProperties"]
    assert submit(template_id="unknown").status_code == 404
    gateway.generate.assert_not_called()


def test_question_resume_and_download(svc):
    generate = svc.report.gateway.generate
    generate.return_value["reason"] = None
    first = waiting(submit(DEMO), "reason")
    assert first["summary"] == "신청 사유를 알려주세요."
    assert first["fields"] == dict(FIELDS, requested_days=2, reason=None)
    assert not svc.config.reports_dir.exists()
    assert client.get("/api/health").json()["ai_connected"]
    final = reply(first, "개인 일정").json()
    assert final["request_id"] == first["request_id"] and final["status"] == "succeeded"
    assert final["fields"] == dict(FIELDS, requested_days=2) and final["draft"] is None
    assert len(final["artifacts"]) == 1
    html = client.get(final["artifacts"][0]["url"])
    assert html.status_code == 200
    for key, value in FIELDS.items():
        assert f"<th>{LABELS[key]}</th><td>{value}</td>" in html.text
    assert reply(first, "재시도").status_code == 409
    assert len(list(svc.config.reports_dir.glob("*.html"))) == 1
    generate.assert_called_once()
    assert not svc.gateway.mock_calls


@pytest.mark.parametrize("name,department", [
    ("시연팀 홍길동", None), ("시연팀 홍길동", "시연팀"), ("홍길동", None),
])
def test_team_and_name_are_separate_in_combined_request(svc, name, department):
    question = ("연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘.\n"
                "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야.\n"
                "메일 제목에 [연차시연-01]을 넣어줘.")
    svc.policy.gateway = None
    generate = svc.report.gateway.generate
    generate.return_value.update(employee_name=name, department=department, reason=None)
    first = waiting(submit(question), "reason")
    assert first["fields"] == dict(FIELDS, requested_days=2, reason=None)
    final = reply(first, "개인 일정").json()
    assert final["status"] == "waiting_confirmation"
    assert final["draft"]["attachments"] == final["artifacts"] and len(final["artifacts"]) == 1
    html = client.get(final["artifacts"][0]["url"]).text
    assert "<th>성명</th><td>홍길동</td>" in html and "<th>소속</th><td>시연팀</td>" in html
    assert "시연팀 시연팀" not in final["draft"]["body_text"]
    generate.assert_called_once()
    assert not svc.gateway.mock_calls


def test_different_team_and_name_are_split(svc):
    svc.report.gateway.generate.return_value.update(employee_name="개발1팀 김하늘", department=None)
    view = submit(FULL.replace("시연팀 홍길동이고", "개발1팀 김하늘입니다.")).json()
    assert view["fields"] == dict(FIELDS, requested_days=2, employee_name="김하늘", department="개발1팀")


def test_multiple_teams_do_not_supply_an_ambiguous_department(svc):
    svc.report.gateway.generate.return_value.update(department=None)
    waiting(submit("기획팀 김하늘입니다. " + FULL), "department")


def test_natural_order_and_korean_duration(svc):
    # 이 예문의 가상 소속도 신청서 생성 전에 실제 조회·판정 경로를 거친다.
    calendar = CalendarAgent(SAMPLE.with_name("legacy.demo.json"))
    calendar.team.team = "운영지원실"
    calendar.team.members[0].name = "김하늘"
    svc.staffing = build_staffing_graph({calendar.team.team: calendar})
    svc.report.gateway.generate.return_value.update(employee_name="김하늘", department="운영지원실", reason="가족 행사")
    result = submit("가족 행사 때문에 2026-12-21 ~ 2026-12-22 이틀 쉬고 싶어요. 운영지원실의 김하늘입니다.",
                    template_id="annual-leave").json()
    assert result["status"] == "succeeded"
    assert result["leave_check"]["decision"] == "available"
    assert result["fields"] == dict(FIELDS, employee_name="김하늘", department="운영지원실",
                                    reason="가족 행사", requested_days=2)


@pytest.mark.parametrize("key,value", [
    ("employee_name", "김철수"), ("department", "재무팀"), ("reason", "병원 방문"),
    ("start_date", "2026-12-20"), ("end_date", "2026-12-23"), ("requested_days", "22"),
])
def test_unsupported_output_not_saved(svc, key, value):
    svc.report.gateway.generate.return_value[key] = value
    view = waiting(submit(), key)
    assert view["fields"][key] is None and not svc.config.reports_dir.exists()


@pytest.mark.parametrize("count", ["", "0일", "-2일", "0.2일", "1.5일"])
def test_inferred_or_invalid_count_blocked(svc, count):
    first = waiting(submit(FULL.replace(" 2일 ", f" {count} ")), "requested_days")
    second = waiting(reply(first, "0.5일"), "requested_days")
    assert reply(second, "2일").json()["status"] == "succeeded"
    svc.report.gateway.generate.assert_called_once()


def test_reversed_dates_wait_for_end_only(svc):
    svc.report.gateway.generate.return_value.update(start_date="2026-12-22", end_date="2026-12-21")
    view = waiting(submit(FULL.replace("21일부터 22일", "22일부터 21일")), "end_date")
    assert view["fields"]["start_date"] == "2026-12-22"
    corrected = reply(view, "2026-12-23").json()
    assert corrected["status"] == "succeeded" and corrected["fields"]["end_date"] == "2026-12-23"
    svc.report.gateway.generate.assert_called_once()


def test_impossible_date(svc):
    svc.report.gateway.generate.return_value["start_date"] = "2026-02-30"
    waiting(submit(FULL.replace("12월 21일부터 22일", "2월 30일부터 12월 22일")), "start_date")


def test_same_day_and_html_escape(svc):
    svc.report.gateway.generate.return_value.update(end_date="2026-12-21", requested_days="1", reason="<b>휴식</b>")
    view = submit("연차신청서 작성해줘. 시연팀 홍길동, 시작일 2026-12-21, 종료일 2026-12-21, 하루, <b>휴식</b>").json()
    assert view["status"] == "succeeded"
    html = client.get(view["artifacts"][0]["url"]).text
    assert "&lt;b&gt;휴식&lt;/b&gt;" in html and "<b>휴식</b>" not in html
    svc.policy.gateway.generate.assert_not_called()


def test_followup_only_fills_missing_fields(svc):
    generate = svc.report.gateway.generate
    generate.return_value.update(reason=None, department=None)
    first = submit(DEMO.replace("시연팀 ", "")).json()
    assert first["missing_fields"] == ["department", "reason"]
    generate.return_value.update(employee_name="김하늘", department="운영실", reason="가족 행사")
    final = reply(first, "운영실입니다. 김하늘과 가족 행사에 갑니다.").json()
    assert final["fields"] == dict(FIELDS, requested_days=2, department="운영실", reason="가족 행사")
    assert "홍길동" not in str(generate.call_args) and generate.call_args.args[0]["asked"] == "department"


def test_policy_gate_and_resume_original_text(svc):
    first = waiting(submit("남은 연차 규정을 확인하고 " + FULL), "policy_question")
    assert first["fields"]["employee_name"] == "홍길동"
    svc.report.gateway.generate.assert_not_called()
    refs = svc.policy.repository.read()
    ids = ["제1조", "제2조"]
    svc.policy.gateway.generate.side_effect = None
    svc.policy.gateway.generate.return_value = {"clause_ids": ids, "answer": " ".join(refs[k].text for k in ids)}
    final = reply(first, "연차 규정을 알려줘").json()
    assert final["status"] == "succeeded" and len(final["citations"]) == 2
    assert final["fields"] == dict(FIELDS, requested_days=2)
    assert FULL in svc.report.gateway.generate.call_args.args[0]["text"]
    assert "제1조" in client.get(final["artifacts"][0]["url"]).text


def test_no_mail_data_sent_to_report_gateway(svc):
    view = submit(FULL + " demo@example.invalid 담당자에게 메일로 보내줘. 메일 제목은 [별도표식]").json()
    assert view["status"] == "waiting_confirmation" and not svc.gateway.mock_calls
    payload = str(svc.report.gateway.generate.call_args)
    assert "별도표식" not in payload and "@" not in payload


def test_unrelated_requests_skip_report(svc):
    for text in ("알아서 처리해", "남은 연차가 며칠이야?", "담당자에게 회의 일정을 묻는 메일을 작성해줘"):
        assert submit(text).status_code == 200
    svc.report.gateway.generate.assert_not_called()


@pytest.mark.parametrize("code,status", [("AI_NOT_CONFIGURED", 503), ("AI_TIMEOUT", 502)])
def test_gateway_failure_no_storage(svc, code, status):
    svc.report.gateway.generate.side_effect = AiError(code)
    response = submit()
    assert response.status_code == status and code not in response.text
    assert not svc.config.reports_dir.exists() and not svc.store.path.exists()


def test_extra_output_cannot_trigger_actions(svc):
    svc.report.gateway.generate.return_value["send_mail"] = True
    assert submit().status_code == 502
    assert not svc.gateway.mock_calls and not svc.config.reports_dir.exists()


def test_write_failure_cannot_prepare_mail(svc, monkeypatch):
    monkeypatch.setattr(svc.reports, "render_and_save", Mock(side_effect=PermissionError("private-path")))
    response = submit(FULL + " 담당자에게 메일로 보내줘.")
    assert response.status_code == 500 and "private-path" not in response.text
    assert not svc.gateway.mock_calls and not svc.store.path.exists()


def test_reason_particle_in_live_example(svc):
    svc.report.gateway.generate.return_value.update(reason="가족 행사 때문에")
    result = submit("가족 행사 때문에 " + DEMO.replace("작성해줘", "써줘")).json()
    assert result["fields"]["reason"] == "가족 행사" and result["status"] == "succeeded"


def test_explicit_duration_without_end_date(svc):
    view = waiting(submit(FULL.replace("21일부터 22일까지 2일", "21일부터 2일간")), "end_date")
    assert view["fields"]["requested_days"] == 2


def test_unknown_reason_stays_missing(svc):
    first = waiting(submit(DEMO), "reason")
    waiting(reply(first, "미정"), "reason")
    assert not svc.config.reports_dir.exists()
    svc.report.gateway.generate.assert_called_once()
