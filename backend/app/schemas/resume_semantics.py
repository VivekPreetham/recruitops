from pydantic import BaseModel, Field


class ResumeProject(BaseModel):
    name: str = Field(description="Short project or role name.")
    summary: str = Field(description="What the candidate did, in one or two sentences.")


class SemanticResume(BaseModel):
    summary: str | None = Field(
        default=None,
        description="One-line professional summary. Null if the text has none.",
    )
    projects: list[ResumeProject] = Field(default_factory=list)
    achievements: list[str] = Field(
        default_factory=list,
        description="Measurable outcomes or highlights stated in the text.",
    )
    education: list[str] = Field(
        default_factory=list,
        description="Degrees or schools mentioned. Empty if none.",
    )
