from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, UUID4

class Body(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

class ProfileInput(Body):
    cv:str=Field("",max_length=60000)
    linkedin:str=Field("",max_length=60000)
    job_description:str=Field("",max_length=30000)

class Github(Body):
    profile_id:UUID4
    url:str=Field("",max_length=300)
    projects:dict[str,str]=Field(default_factory=dict,max_length=3)

class Start(Body):
    persist:bool=False
    profile_id:UUID4|None=None
    limit:int=Field(10,ge=1,le=10)
    level:Literal["auto","foundation","implementation","trade-off"]="auto"
    clarify_dates:bool=True

class Session(Body):
    session_id:UUID4

class Answer(Session):
    answer:str=Field(min_length=1,max_length=3000)
    revision:int=Field(ge=0)
