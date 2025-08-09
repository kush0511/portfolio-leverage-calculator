# Frontend (Svelte)

This is a Svelte + Vite dashboard for the Portfolio Leverage project. It connects to the FastAPI backend and displays leverage KPIs and position details.

## Run with Docker

```bash
cd ..
docker-compose up -d --build
# dashboard: http://localhost:8080
```

## Dev Setup (Local Vite)

```bash
npm install
npm run dev
# open http://localhost:5173
```

The dev server proxies API calls to `http://127.0.0.1:8000` (see `vite.config.ts`). No credentials are sent from the browser. The backend reads from IBeam which you authenticate to locally at `https://localhost:5500`.

## Build

```bash
npm run build
npm run preview
```

## Security Notes
- The frontend never asks for IBKR credentials.
- All sensitive auth is handled between the user and IBeam locally.
- CORS on the backend is restricted to `localhost:5173` for dev.


