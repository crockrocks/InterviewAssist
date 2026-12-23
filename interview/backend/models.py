"""Request bodies. Everything a client sends is validated and size-limited here."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)]

Role = Literal['recruiter', 'candidate']
JobStatus = Literal['draft', 'open', 'closed']
Stage = Literal['applied', 'shortlisted', 'interview', 'offer', 'hired', 'rejected']


class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class RegisterIn(Body):
    name: Name
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    role: Role
    company: Short = ''

    @model_validator(mode='after')
    def _company(self):
        if self.role == 'recruiter' and not self.company:
            raise ValueError('Company is required for a recruiter account.')
        return self


class LoginIn(Body):
    email: EmailStr
    password: str = Field(max_length=200)


class DemoIn(Body):
    role: Role


class Criterion(Body):
    id: Annotated[str, StringConstraints(pattern=r'^[a-z0-9]{1,12}$')]
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    must: bool = False
    weight: int = Field(default=2, ge=1, le=3)


class JobIn(Body):
    title: Name
    location: Short = ''
    level: Short = ''
    pay: Short = ''
    summary: Line = ''
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=40, max_length=8000)]
    status: JobStatus = 'open'
    criteria: list[Criterion] = Field(default=[], max_length=10)

    @model_validator(mode='after')
    def _unique_ids(self):
        if len({c.id for c in self.criteria}) != len(self.criteria):
            raise ValueError('Two criteria share an id.')
        return self


class CriteriaDraftIn(Body):
    title: Name
    level: Short = ''
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=40, max_length=8000)]


class Experience(Body):
    company: Short = ''
    title: Short = ''
    duration: Short = ''
    responsibilities: list[Line] = Field(default=[], max_length=20)


class Project(Body):
    name: Short = ''
    details: list[Line] = Field(default=[], max_length=20)


class Education(Body):
    institution: Short = ''
    degree: Short = ''
    year: Short = ''


class ProfileIn(Body):
    name: Name
    phone: Short = ''
    position: Short = ''
    linkedin: Short = ''
    github: Short = ''
    skills: list[Short] = Field(default=[], max_length=80)
    experiences: list[Experience] = Field(default=[], max_length=20)
    projects: list[Project] = Field(default=[], max_length=20)
    educations: list[Education] = Field(default=[], max_length=10)
    certifications: list[Short] = Field(default=[], max_length=30)
    resumeFileId: str


class ApplyIn(Body):
    note: Long = ''


class StageIn(Body):
    expected: Stage
    to: Stage


class NoteIn(Body):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class DeleteAccountIn(Body):
    password: str = Field(default='', max_length=200)
