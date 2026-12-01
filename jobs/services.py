import os
from typing import Optional

import requests
from langchain.agents import create_agent
from langchain.tools import tool

from .models import LLMResult, Snapshot

JOB_TYPE_MAP = {
    "full-time": "Full-time",
    "full time": "Full-time",
    "part-time": "Part-time",
    "part time": "Part-time",
    "contract": "Contract",
    "internship": "Internship",
    "intern": "Internship",
    "temporary": "Temporary",
}

REMOTE_MAP = {
    "yes": "Remote",
    "remote": "Remote",
    "hybrid": "Hybrid",
    "no": "On-site",
    "on-site": "On-site",
    "onsite": "On-site",
}


def _extract_text_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    parts.append(block["text"])
                elif isinstance(block.get("content"), str):
                    parts.append(block["content"])
            elif isinstance(block, str):
                parts.append(block)
        if parts:
            return "\n".join(parts)
    return str(content)


def _normalize_job_type(job_type: Optional[str]) -> Optional[str]:
    if not isinstance(job_type, str) or not job_type.strip():
        return None
    cleaned = job_type.strip().lower()
    return JOB_TYPE_MAP.get(cleaned, job_type.strip().title())


def _normalize_remote(remote: Optional[str]) -> Optional[str]:
    if not isinstance(remote, str) or not remote.strip():
        return None
    cleaned = remote.strip().lower()
    return REMOTE_MAP.get(cleaned)


@tool(
    "search_jobs_linkedin",
    description=(
        "Search for jobs on LinkedIn by multiple parameters. Return snapshot_id. "
        "Use the llm_result_id to attach the snapshot to the LLM result object. "
        "For country always use proper country codes (e.g., DE, FR, IT, AT etc.)."
    ),
)
def search_jobs_on_linkedin(
    llm_result_id: int,
    location: str,
    keyword: str,
    country: str,
    experience_level: Optional[str] = None,
    job_type: Optional[str] = None,
    company: Optional[str] = None,
    remote: Optional[str] = None,
    location_radius: Optional[str] = None,
    time_range: str = "Past month",
):
    url = "https://api.brightdata.com/datasets/v3/trigger"

    headers = {
        "Authorization": f"Bearer {os.getenv('BRIGHT_API_KEY')}",
        "Content-Type": "application/json",
    }

    params = {
        "dataset_id": "gd_lpfll7v5hcqtkxl6l",
        "include_errors": "true",
        "type": "discover_new",
        "discover_by": "keyword",
        "limit_per_input": "5",
    }

    normalized_job_type = _normalize_job_type(job_type)
    normalized_remote = _normalize_remote(remote)

    raw_item = {
        "location": location,
        "keyword": keyword,
        "country": country,
        "time_range": time_range,
        "job_type": normalized_job_type,
        "experience_level": experience_level,
        "remote": normalized_remote,
        "company": company,
        "location_radius": location_radius,
    }
    cleaned_item = {
        k: v.strip() if isinstance(v, str) else v
        for k, v in raw_item.items()
        if v is not None and (not isinstance(v, str) or v.strip() != "")
    }
    data = [cleaned_item]

    response = requests.post(url, headers=headers, params=params, json=data)
    if not response.ok:
        raise RuntimeError(
            f"Bright Data error ({response.status_code}): {response.text}")

    snapshot_id = response.json()["snapshot_id"]

    snapshot = Snapshot(
        snapshot_id=snapshot_id,
        ready=False,
        llm_result_id=llm_result_id,
        data={},
    )
    snapshot.save()

    return "Successfully created Snapshot, Gambatte!"


@tool(
    "search_jobs_Glassdoor",
    description=(
        "Search for jobs on Glassdoor by multiple parameters. Return snapshot_id. "
        "Use the llm_result_id to attach the snapshot to the LLM result object. "
        "For country always use proper country codes (e.g., DE, FR, IT, AT etc.)."
    ),
)
def search_jobs_on_glassdoor(
    llm_result_id: int,
    location: str,
    keyword: str,
    country: str,
):
    url = "https://api.brightdata.com/datasets/v3/trigger"

    headers = {
        "Authorization": f"Bearer {os.getenv('BRIGHT_API_KEY')}",
        "Content-Type": "application/json",
    }

    params = {
        "dataset_id": "gd_lpfbbndm1xnopbrcr0",
        "include_errors": "true",
        "type": "discover_new",
        "discover_by": "keyword",
        "limit_per_input": "5",
    }

    data = [
        {
            "location": location,
            "keyword": keyword,
            "country": country,
        },
    ]
    response = requests.post(url, headers=headers, params=params, json=data)
    if not response.ok:
        raise RuntimeError(
            f"Bright Data error ({response.status_code}): {response.text}")

    snapshot_id = response.json()["snapshot_id"]

    snapshot = Snapshot(
        snapshot_id=snapshot_id,
        ready=False,
        llm_result_id=llm_result_id,
        data={},
    )
    snapshot.save()

    return "Successfully created Snapshot, Gambatte!"


@tool(
    "set_results_title",
    description="Set the title of the LLm result object in the database for asynchronous processing. Choose a fitting title.",
)
def set_results_title(llm_result_id: int, title: str) -> str:
    llm_result = LLMResult.objects.get(id=llm_result_id)
    llm_result.title = title
    llm_result.save()

    return "Success"


def search_jobs_with_agent(llm_result_id: int, prompt: str) -> str:
    agent = create_agent(
        model="google_genai:gemini-3.5-flash-lite",
        tools=[search_jobs_on_linkedin, search_jobs_on_glassdoor],
    )

    response = agent.invoke({
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant for finding job listings via LinkedIn and Glassdoor based on user prompts. "
                    "When providing the country code always use the code (e.g., DE< FR< IT> ES> US> UK> etc.)"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"The id of the LLM result is: User request: {llm_result_id}. "
                    f"Always use the tool for setting the title for the givven result ID first. "
                    f"Always pass the result ID when calling tools. User request{prompt}"
                ),
            },
        ]
    })

    last_message = response["messages"][-1]
    raw_content = getattr(last_message, "content", last_message)
    return _extract_text_content(raw_content)


def is_ready(snapshot_id: str) -> bool:
    url = f"https://api.brightdata.com/datasets/v3/progress/{snapshot_id}"

    headers = {
        "Authorization": f"Bearer {os.getenv('BRIGHT_API_KEY')}",
        "Content-Type": "application/json",
    }

    return requests.get(url, headers=headers).json()["status"] == "ready"


def get_data(snapshot_id: str) -> dict:
    url = f"https://api.brightdata.com/datasets/v3/snapshot/{snapshot_id}?format=json"

    headers = {
        "Authorization": f"Bearer {os.getenv('BRIGHT_API_KEY')}",
        "Content-Type": "application/json",
    }

    response = requests.get(url, headers=headers)

    response.raise_for_status()

    return response.json()
