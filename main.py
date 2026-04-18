from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from iac_agent.agent import root_agent

load_dotenv()

app = FastAPI(title="iac-agent-app", version="0.1.0")
session_service = InMemorySessionService()
runner = Runner(
    agent=root_agent,
    app_name="iac-agent-app",
    session_service=session_service,
)


class RunRequest(BaseModel):
    user_id: str = Field(..., description="Unique user identifier")
    session_id: str = Field(..., description="Session identifier")
    message: str = Field(..., description="User request for the IaC coordinator")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/run")
async def run_agent(request: RunRequest) -> dict[str, Any]:
    try:
        result = await runner.run_async(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=request.message,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"result": result}


@app.post("/run_sse")
async def run_agent_sse(request: RunRequest) -> Any:
    try:
        return runner.run_sse(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=request.message,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
