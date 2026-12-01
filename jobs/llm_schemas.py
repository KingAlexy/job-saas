from typing import Optional
from pydantic import BaseModel, Field

class JobListing(BaseModel):
    title: str = Field(..., description='A meaningful title representing this job listing.')
    job_url: str = Field(..., description='Link to the job listing.')
    job_type: Optional[str] = Field(..., description='The type of job (full-time, part-time, internship)')
    level: Optional[str] = Field(..., description='The level of position (entry level, senior level)')
    summary: Optional[str] = Field(..., description='A short and concise summary of the job')
    salary: Optional[str] = Field(..., description='The salary that was specified')
    posted: Optional[str] = Field(..., description='When the job was posted')
    applicants: Optional[int] = Field(None, description='How many applicants the job already has as an integer.')
    
class JobListings(BaseModel):
    listings: list[JobListing]