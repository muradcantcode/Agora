from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


ID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Text = Annotated[str, Field(max_length=12000)]


class Agent(Strict):
    id: ID
    provider: ID
    model: str = Field(default="", pattern=r"^(?:[a-zA-Z0-9][a-zA-Z0-9_.:/\[\]-]{0,150})?$")
    effort: str = Field(default="", pattern=r"^[a-z]{0,24}$")
    manual: bool = False
    role: str = Field(default="", max_length=600)
    participant: bool = True
    implement: bool = False


class Config(Strict):
    mode: str = "parallel"
    agents: list[Agent] = Field(min_length=1, max_length=8)
    chair: ID
    concurrent: int = Field(default=3, ge=1, le=6)
    timeout: int = Field(default=300, ge=5, le=3600)
    budget: int = Field(default=24, ge=1, le=64)
    rounds: int = Field(default=1, ge=1, le=4)
    synthesis: bool = False
    anonymous: bool = True
    share: bool = True
    consensus: bool = False
    length: Literal["brief", "standard", "detailed"] = "standard"
    topology: Literal["all", "ring", "chair"] = "all"
    criteria: dict[Name, int] = Field(
        default_factory=lambda: {"Soundness": 4, "Evidence": 3, "Clarity": 2}, max_length=12
    )
    propose: bool = False
    classify: bool = False
    tools: bool = False
    writes: bool = False
    tests: bool = False
    files: list[Name] = Field(default_factory=list, max_length=30)

    @model_validator(mode="before")
    @classmethod
    def default_synthesis(cls, data):
        if isinstance(data, dict) and "synthesis" not in data:
            data = dict(data, synthesis=data.get("mode", "parallel") != "parallel")
        return data

    @property
    def members(self):
        return [a.id for a in self.agents if a.participant]

    def agent(self, id):
        return next(a for a in self.agents if a.id == id)

    @model_validator(mode="after")
    def valid(self):
        ids = [a.id for a in self.agents]
        if len(set(ids)) != len(ids) or not self.members or self.chair not in ids:
            raise ValueError("Choose distinct advisors and a chair.")
        if not self.criteria or any(not 1 <= v <= 100 for v in self.criteria.values()):
            raise ValueError("Use 1–12 criteria with weights from 1 to 100.")
        if self.mode != "coding" and (self.writes or self.tools or self.files or self.tests):
            raise ValueError("Workspace permissions are only available in Coding.")
        if self.tests and not (self.tools and self.writes):
            raise ValueError("Sandboxed tests need isolated writes and tool consent.")
        return self


class Source(Strict):
    kind: Literal["document", "conversation", "answer"]
    run: ID | None = None
    id: ID
    recipients: list[ID] = Field(min_length=1, max_length=8)


class Submission(Strict):
    prompt: str = Field(min_length=1, max_length=100000)
    config: Config
    project: ID = "inbox"
    conversation: ID | None = None
    sources: list[Source] = Field(default_factory=list, max_length=20)
