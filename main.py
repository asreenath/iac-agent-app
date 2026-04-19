from __future__ import annotations

import os
from contextlib import aclosing
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from iac_agent.agent import root_agent

load_dotenv()

app = FastAPI(title="iac-agent-app", version="0.1.0")
session_service = InMemorySessionService()
runner = Runner(
    agent=root_agent,
    app_name="iac-agent-app",
    session_service=session_service,
    auto_create_session=True,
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
        content = types.Content(
            role="user", parts=[types.Part(text=request.message)]
        )
        final_text = ""
        final_author = ""
        async with aclosing(
            runner.run_async(
                user_id=request.user_id,
                session_id=request.session_id,
                new_message=content,
            )
        ) as event_stream:
            async for event in event_stream:
                if event.content and event.content.parts:
                    text = "".join(
                        part.text or "" for part in event.content.parts
                    )
                    if text:
                        final_text = text
                        final_author = event.author
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"author": final_author, "result": final_text}


@app.post("/run_sse")
async def run_agent_sse(request: RunRequest) -> StreamingResponse:
    content = types.Content(
        role="user", parts=[types.Part(text=request.message)]
    )

    async def event_generator():
        try:
            async with aclosing(
                runner.run_async(
                    user_id=request.user_id,
                    session_id=request.session_id,
                    new_message=content,
                )
            ) as event_stream:
                async for event in event_stream:
                    if event.content and event.content.parts:
                        text = "".join(
                            part.text or "" for part in event.content.parts
                        )
                        if text:
                            yield f"data: {text}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as exc:
            yield f"data: ERROR: {exc}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
