"""수업용 달력. 날짜는 한국 기준 종일 일정이며 시작일과 종료일 모두 포함한다."""
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from app.models.contracts import Contract

SAMPLE = Path(__file__).resolve().parents[2] / "data/calendar/team.demo.json"


class Member(Contract):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)


class Leave(Contract):
    member_id: str
    start: date
    end: date


class TeamCalendar(Contract):
    is_sample: Literal[True]
    team: str = Field(min_length=1)
    from_date: date
    to_date: date
    minimum_staff: int = Field(ge=1)
    members: list[Member] = Field(min_length=1)
    leave: list[Leave]

    @model_validator(mode="after")
    def check_sample(self):
        ids = {m.id for m in self.members}
        if len(ids) != len(self.members) or len({m.name for m in self.members}) != len(ids):
            raise ValueError("수업용 팀원 ID와 이름은 각각 고유해야 합니다.")
        if self.minimum_staff > len(ids) or self.from_date > self.to_date:
            raise ValueError("팀 규칙과 자료 기간을 확인하세요.")
        for event in self.leave:
            if event.member_id not in ids or not self.from_date <= event.start <= event.end <= self.to_date:
                raise ValueError("팀원 또는 일정 범위가 올바르지 않습니다.")
        return self


class Day(Contract):
    day: date
    absent: list[str]


class CalendarAgent:
    def __init__(self, source: Path = SAMPLE):
        self.team = TeamCalendar.model_validate_json(source.read_bytes())

    def lookup(self, applicant_id: str, start: date, end: date) -> list[Day]:
        if applicant_id not in {m.id for m in self.team.members}:
            raise ValueError("등록되지 않은 신청자입니다.")
        if not self.team.from_date <= start <= end <= self.team.to_date:
            raise ValueError("수업용 자료 기간을 벗어났습니다.")
        days = []
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            absent = {event.member_id for event in self.team.leave if event.start <= day <= event.end}
            absent.discard(applicant_id)
            days.append(Day(day=day, absent=[m.name for m in self.team.members if m.id in absent]))
        return days
