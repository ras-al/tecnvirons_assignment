# Realtime AI Backend (WebSockets + Supabase + LLM)

This project is a high-performance, asynchronous Python backend simulating a real-time conversational session. It implements bi-directional WebSockets, complex LLM interaction (Function Calling), and post-session automation using **FastAPI**, **Supabase**, and **Groq (Llama 3)**.

## Features
* **Real-time Streaming:** Immediate token-by-token responses via WebSockets.
* **Complex Interaction:** Detects user intent to execute tools (e.g., `get_weather`) and feeds results back to the LLM.
* **Asynchronous Persistence:** Logs every event (user message, AI token, tool output) to Supabase without blocking the chat.
* **Post-Session Automation:** Automatically triggers a summarization job when the client disconnects.

## Prerequisites
* Python 3.10+
* Supabase Account (PostgreSQL)
* Groq API Key (for LLM inference)

## Setup Instructions

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/ras-al/tecnvirons_assignment
    cd tecnvirons_assignment
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Configuration:**
    Create a `.env` file in the root directory:
    ```env
    SUPABASE_URL="your_supabase_url"
    SUPABASE_KEY="your_supabase_service_role_key"
    GROQ_API_KEY="gsk_..."
    ```

4.  **Database Setup (Supabase):**
    Run the SQL commands found in `schema.sql` inside your Supabase SQL Editor to create the required tables (`sessions` and `session_events`).

## How to Run

1.  **Start the Backend:**
    ```bash
    uvicorn main:app --reload
    ```
2.  **Start the Client:**
    Open `index.html` in your web browser.
3.  **Test:**
    * Click **Connect**.
    * Type "What is the weather in London?" to test the Function Calling.
    * Refresh the page to disconnect and trigger the automatic summarization (check Supabase `sessions` table).

## Design Choices
* **Framework:** **FastAPI** was chosen for its native asynchronous support (`async`/`await`), which is critical for handling WebSocket connections and non-blocking database operations concurrently.
* **Database:** **Supabase** (PostgreSQL) provides a robust relational schema to strictly define session metadata vs. granular event logs.
* **LLM Provider:** **Groq** was selected for its ultra-low latency inference, ensuring the "real-time" streaming requirement feels instantaneous.
* **Protocol:** **WebSockets** were used instead of HTTP polling to enable true bi-directional communication and maintain a persistent connection state.
