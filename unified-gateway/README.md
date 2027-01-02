# SmartMoney Unified Gateway & Login Shell (Port 8000)

Local unified gateway connecting **Member 2 (`:8001`)**, **Member 3 (`:8002`)**, and **Member 4 (`:8003`)** under one URL (`http://localhost:8000`) with Supabase Auth, Google Sign-In/Sign-Up support, User Profile management, and a Groww-inspired Home Dashboard.

## Setup
1. Copy `.env.gateway.example` to `.env.gateway` and add your Supabase project keys.
2. Start Member 2 (`:8001`), Member 3 (`:8002`), and Member 4 (`:8003`).
3. Start the gateway from `unified-gateway/`:
   ```powershell
   uvicorn unified_gateway:app --host 127.0.0.1 --port 8000
   ```
4. Open `http://localhost:8000` in your browser.
