"""STEP 8-2~3. 요청별로 새 상태를 만들고 팀원 일정 조회에서 종료한다."""
from dataclasses import replace
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.calendar import CalendarAgent, Day
from app.agents.orchestrator import Orchestrator
from app.agents.policy import PolicyAgent
from app.agents.report import ReportAgent, collect
from app.core.config import settings
from app.models.contracts import Contact, LeaveFields


class LeaveState(TypedDict, total=False):
    text: str
    applicant_id: str
    start: date
    end: date
    clauses: list[str]
    days: list[Day]
    question: str
    steps: list[str]


def build_leave_graph(calendar: CalendarAgent):
    # 별도 수업 서버에서만 실행한다. 사용자의 AI 설정과 관계없이 로컬 추출을 사용한다.
    config = replace(settings, ai_provider="disabled", gmail_enabled=False, mock_inbox=False)
    planner = Orchestrator(config)
    policy = PolicyAgent(config.policies_dir, Contact(name="시연 담당자", email="demo@example.invalid"),
                         config=config)
    report = ReportAgent(config)
    team = calendar.team

    def plan(state: LeaveState):
        steps = planner.plan(state["text"], "annual-leave")
        result = {"steps": ["plan"]}
        if "연차" not in state["text"] or any(t.kind.startswith("mail") for t in steps):
            result["question"] = "연차 일정 조회만 지원합니다. 메일 요청은 제외해 주세요."
        return result

    def read_policy(state: LeaveState):
        answer = policy.answer("연차 신청 규정을 알려줘")
        if not answer.answerable or {ref.clause_id for ref in answer.citations} != {"제1조", "제2조"}:
            raise ValueError("시연 규정의 근거를 확인할 수 없습니다.")
        return {"steps": state["steps"] + ["policy"], "clauses": [c.clause_id for c in answer.citations]}

    def extract(state: LeaveState):
        fields = LeaveFields()
        collect(fields, report.extract(state["text"]))
        result = {"steps": state["steps"] + ["report"]}
        member = next((m for m in team.members if m.name == fields.employee_name), None)
        if not member or fields.department != team.team:
            result["question"] = f"{team.team} 소속 가상 팀원의 이름을 입력해 주세요."
        elif not fields.start_date or not fields.end_date:
            result["question"] = "시작일과 종료일을 연도부터 순서대로 입력해 주세요."
        elif not team.from_date <= fields.start_date <= fields.end_date <= team.to_date:
            result["question"] = f"시연 자료는 {team.from_date} ~ {team.to_date} 기간만 있습니다."
        else:
            result.update(applicant_id=member.id, start=fields.start_date, end=fields.end_date)
        return result

    def lookup(state: LeaveState):
        days = calendar.lookup(state["applicant_id"], state["start"], state["end"])
        return {"steps": state["steps"] + ["calendar"], "days": days}

    graph = StateGraph(LeaveState)
    graph.add_node("plan", plan)
    graph.add_node("policy", read_policy)
    graph.add_node("report", extract)
    graph.add_node("calendar", lookup)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda s: END if s.get("question") else "policy", [END, "policy"])
    graph.add_edge("policy", "report")
    graph.add_conditional_edges("report", lambda s: END if s.get("question") else "calendar", [END, "calendar"])
    graph.add_edge("calendar", END)
    return graph.compile()
