import os
import time
import json
import asyncio
from datetime import datetime
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()
supabase: Client = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

aclient = AsyncOpenAI(
    api_key=os.getenv("GROQ_API_KEY"), 
    base_url="https://api.groq.com/openai/v1"
)

GROQ_MODEL = "llama-3.3-70b-versatile"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a location",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"}
                },
                "required": ["location"]
            }
        }
    }
]

async def get_weather(location: str):
    return json.dumps(
        {"location": location, "temperature": "24°C", "condition": "Sunny"}
    )

async def log_event(session_id: str, role: str, content: str):
    data = {"session_id": session_id, "role": role, "content": content}
    await asyncio.to_thread(
        lambda: supabase.table("session_events").insert(data).execute()
    )

async def create_session(session_id: str, user_id: str):
    data = {"session_id": session_id, "user_id": user_id}
    await asyncio.to_thread(
        lambda: supabase.table("sessions").insert(data).execute()
    )

async def update_session_summary(session_id: str, summary: str, start_time: float):
    end_time = datetime.now().isoformat()
    duration = time.time() - start_time
    data = {
        "end_time": end_time,
        "duration_seconds": duration,
        "summary": summary
    }
    await asyncio.to_thread(
        lambda: supabase.table("sessions")
        .update(data)
        .eq("session_id", session_id)
        .execute()
    )

async def generate_summary(session_id: str):
    response = await asyncio.to_thread(
        lambda: supabase.table("session_events")
        .select("*")
        .eq("session_id", session_id)
        .order("id")
        .execute()
    )
    logs = response.data

    if not logs:
        return "No conversation occurred."

    conversation_text = "\n".join(
        [f"{log['role']}: {log['content']}" for log in logs]
    )

    try:
        res = await aclient.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Summarize this conversation concisely in one sentence."
                },
                {"role": "user", "content": conversation_text}
            ]
        )
        return res.choices[0].message.content
    except Exception:
        return "Summary generation failed."

@app.websocket("/ws/session/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()

    user_id = "user_123"
    start_timestamp = time.time()
    await create_session(session_id, user_id)

    conversation_history = [
        {
            "role": "system",
            "content": "You are a helpful AI assistant. Use tools when necessary."
        }
    ]

    try:
        while True:
            data = await websocket.receive_text()

            conversation_history.append({"role": "user", "content": data})
            await log_event(session_id, "user", data)

            try:
                response = await aclient.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=conversation_history,
                    tools=tools,
                    tool_choice="auto"
                )

                msg = response.choices[0].message

                if msg.tool_calls:
                    tool_call = msg.tool_calls[0]
                    fn_name = tool_call.function.name
                    fn_args = json.loads(tool_call.function.arguments)

                    if fn_name == "get_weather":
                        await websocket.send_text(
                            f"[System: Checking weather for {fn_args.get('location')}...]"
                        )

                        tool_result = await get_weather(fn_args.get("location"))

                        conversation_history.append(msg)
                        conversation_history.append(
                            {
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": tool_result
                            }
                        )

                stream = await aclient.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=conversation_history,
                    stream=True
                )

                ai_response_content = ""
                await websocket.send_text("AI_START")

                async for chunk in stream:
                    if chunk.choices[0].delta.content:
                        token = chunk.choices[0].delta.content
                        ai_response_content += token
                        await websocket.send_text(token)

                await websocket.send_text("AI_END")

                conversation_history.append(
                    {"role": "assistant", "content": ai_response_content}
                )
                await log_event(session_id, "assistant", ai_response_content)

            except Exception:
                await websocket.send_text("AI_START")
                await websocket.send_text(
                    "I encountered an error processing your request."
                )
                await websocket.send_text("AI_END")

    except WebSocketDisconnect:
        summary = await generate_summary(session_id)
        await update_session_summary(session_id, summary, start_timestamp)
