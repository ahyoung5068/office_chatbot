"""STEP 8-4. 신청서 작성 직전에 호출하는 LangGraph. 사유와 메일은 전달받지 않는다."""
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.calendar import CalendarAgent, SAMPLE
from app.models.contracts import LeaveCheck, StaffingDay


PERIOD_FIELDS = ["start_date", "end_date", "requested_days"]


class StaffingState(TypedDict, total=False):
    department: str
    employee_name: str
    start: date
    end: date
    days: list[StaffingDay]
    minimum: int
    check: LeaveCheck


def build_staffing_graph(calendars: dict[str, CalendarAgent]):
    def unknown(message, fields):
        return {"check": LeaveCheck(decision="unknown", message=message, retry_fields=fields)}

    def lookup(state: StaffingState):
        calendar = calendars.get(state["department"])
        if calendar is None:
            return unknown("팀 명부가 없습니다. 소속을 다시 입력해 주세요. 예) AI개발팀", ["department"])
        team = calendar.team
        person = next((m for m in team.members if m.name == state["employee_name"]), None)
        if not person:
            return unknown(f"{team.team} 명부에서 찾을 수 없습니다. 성명을 다시 입력해 주세요.", ["employee_name"])
        start, end = state["start"], state["end"]
        if not team.from_date <= start <= end <= team.to_date:
            return unknown(f"시연 기간은 {team.from_date} ~ {team.to_date}입니다. 기간을 다시 선택해 주세요.",
                           PERIOD_FIELDS)
        rows = calendar.lookup(person.id, start, end)
        own = [e for e in team.leave if e.member_id == person.id]
        days = [StaffingDay(day=row.day, absent=row.absent,
                            remaining=len(team.members) - len(row.absent) - 1,
                            already_on_leave=any(e.start <= row.day <= e.end for e in own))
                for row in rows]
        if len(days) != (end - start).days + 1 or any(
                (d.day - start).days != i for i, d in enumerate(days)):
            return unknown("일부 날짜의 일정이 없습니다. 기간을 다시 확인해 주세요.", PERIOD_FIELDS)
        return {"days": days, "minimum": team.minimum_staff}

    def route(state: StaffingState):
        if state.get("check"):
            return END
        if any(d.already_on_leave or d.remaining < state["minimum"] for d in state["days"]):
            return "hold"
        return "available"

    def hold(state: StaffingState):
        reasons = []
        for day in state["days"]:
            if day.already_on_leave:
                reasons.append(f"{day.day} 본인 연차 중복")
            elif day.remaining < state["minimum"]:
                reasons.append(f"{day.day} 근무 {day.remaining}명 (최소 {state['minimum']}명)")
        return {"check": LeaveCheck(
            decision="blocked", days=state["days"], minimum_staff=state["minimum"],
            message="신청 보류 · " + ", ".join(reasons) + ". 다른 기간을 선택해 주세요.",
            retry_fields=PERIOD_FIELDS)}

    def available(state: StaffingState):
        return {"check": LeaveCheck(
            decision="available", days=state["days"], minimum_staff=state["minimum"],
            message="신청 가능 · 모든 신청일에 최소 근무 인원을 충족합니다.")}

    graph = StateGraph(StaffingState)
    graph.add_node("calendar", lookup)
    graph.add_node("hold", hold)
    graph.add_node("available", available)
    graph.add_edge(START, "calendar")
    graph.add_conditional_edges("calendar", route, ["hold", "available", END])
    graph.add_edge("hold", END)
    graph.add_edge("available", END)
    return graph.compile()


def demo_calendars():
    calendars = [CalendarAgent(path) for path in (SAMPLE, SAMPLE.with_name("legacy.demo.json"))]
    return {c.team.team: c for c in calendars}
