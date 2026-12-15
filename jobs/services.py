import os
from typing import Optional
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama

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


@tool(parse_docstring=True)
def search_jobs_on_linkedin(
    llm_result_id: int,
    keyword: str,
    location: str = "",
    country: str = "",
    experience_level: Optional[str] = None,
    job_type: Optional[str] = None,
    company: Optional[str] = None,
    remote: Optional[str] = None,
    location_radius: Optional[str] = None,
    time_range: str = "Past month",
) -> str:
    """Search LinkedIn jobs by role/skills keyword and geographic location.

    Args:
        llm_result_id: ID of the LLMResult record tracking this search.
        keyword: Job title, role, or skills ONLY (e.g., "frontend developer"). Never put a city or country name here.
        location: City, state, or country ONLY (e.g., "Uyo, Nigeria", "Remote").
        country: 2-letter ISO country code (e.g., "NG", "US", "GB").
    """
    url = "https://api.brightdata.com/datasets/v3/trigger"

    headers = {
        "Authorization": f"Bearer {_get_brightdata_key()}",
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


@tool(parse_docstring=True)
def search_jobs_on_glassdoor(
    llm_result_id: int,
    location: str,
    keyword: str,
    country: str,
) -> str:
    """Search Glassdoor jobs by role/skills keyword and geographic location.

    Use the llm_result_id to attach the snapshot to the LLM result object.

    Args:
        llm_result_id: ID of the LLMResult record tracking this search.
        location: City, state, or country ONLY (e.g., "Uyo, Nigeria", "Remote").
        keyword: Job title, role, or skills ONLY (e.g., "frontend developer"). Never put a city or country name here.
        country: 2-letter ISO country code (e.g., "NG", "US", "GB", "DE", "FR").
    """

    url = "https://api.brightdata.com/datasets/v3/trigger"

    headers = {
        "Authorization": f"Bearer {_get_brightdata_key()}",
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


def _is_truthy(val: str | None) -> bool:
    return (val or "").strip().lower() in {"1", "true", "yes", "on"}


def get_llm():
    """Return the configured chat model, gating local Ollama behind USE_LOCAL_OLLAMA."""
    use_local_ollama = _is_truthy(os.getenv("USE_LOCAL_OLLAMA", "false"))
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    gemini_llm = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        temperature=0,
    )

    if not use_local_ollama:
        # personal local ollama is disabled: always use gemini so shared/cloned setups stay clean
        return gemini_llm

    ollama_llm = ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
        temperature=0,
        num_ctx=8192,
    )

    if provider == "ollama":
        return ollama_llm
    if provider == "gemini":
        return gemini_llm
    if provider == "auto":
        return ollama_llm.with_fallbacks([gemini_llm])

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def search_jobs_with_agent(llm_result_id: int, prompt: str) -> str:
    agent = create_agent(
        model="google_genai:gemini-3.5-flash-lite",
        tools=[search_jobs_on_linkedin,
               search_jobs_on_glassdoor, set_results_title],
    )

    response = agent.invoke({
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a precise job-search routing assistant. "
                    "Split user prompts into 'keyword' (job title/role/skills, e.g. 'frontend developer') "
                    "and 'location' (city/region/country, e.g. 'Uyo, Nigeria'). "
                    "NEVER put a city or country name into 'keyword'. "
                    "When providing country codes, always use standard ISO country codes. "
                    "Call the job search tools and set the result title cleanly."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"The id of the LLM result is {llm_result_id}. "
                    f"User request: {prompt}\n"
                    "Extract role into keyword and place into location, call the search tools, "
                    "and call set_results_title with a concise search title."
                ),
            },
        ]
    })

    last_message = response["messages"][-1]
    raw_content = getattr(last_message, "content", last_message)
    return _extract_text_content(raw_content)


def _get_brightdata_key() -> str | None:
    return os.getenv("BRIGHTDATA_API_KEY") or os.getenv("BRIGHT_API_KEY")


def is_ready(snapshot_id: str) -> bool:
    url = f"https://api.brightdata.com/datasets/v3/progress/{snapshot_id}"

    headers = {
        "Authorization": f"Bearer {_get_brightdata_key()}",
        "Content-Type": "application/json",
    }

    return requests.get(url, headers=headers).json()["status"] == "ready"


def get_data(snapshot_id: str) -> dict:
    url = f"https://api.brightdata.com/datasets/v3/snapshot/{snapshot_id}?format=json"

    headers = {
        "Authorization": f"Bearer {_get_brightdata_key()}",
        "Content-Type": "application/json",
    }

    response = requests.get(url, headers=headers)

    response.raise_for_status()

    return response.json()
