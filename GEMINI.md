
# Portfolio Leverage & Implied Rate Analysis Platform (PAIRAP)

**Authors:** Kushal Sai Gunturi  
**Version:** 1.1  
**Last Updated:** 2025-07-26

---


## Environment Variables

| Variable Name   | Description                        | Example Value         | Required? |
|-----------------|------------------------------------|----------------------|-----------|
| IBKR_API_URL    | IBKR API endpoint                  | https://...          | Yes       |
| DATABASE_URL    | PostgreSQL connection string        | postgres://...       | Yes       |
| REDIS_URL       | Redis connection string             | redis://...          | Yes       |
| JWT_SECRET      | JWT signing secret                  | supersecret          | Yes       |
| CLIENT_PORTAL_URL | IBKR Client Portal endpoint       | https://...          | Yes       |
| EMAIL_SMTP_URL  | SMTP server for notifications       | smtp://...           | Optional  |
| ...             | ...                                 | ...                  | ...       |

---


## 1. Core Structure & Purpose


---

### Appendix B: API Specifications

**OpenAPI/Swagger**

- `POST /api/login`
  - Request: `{ email: string, password: string }`
  - Responses:
    - `200 { "success": true }`
    - `401 { "error": "Invalid credentials" }`
    - `429 { "error": "Too many requests" }`
- `GET /api/portfolio`
  - Auth: Bearer JWT or session cookie
  - Responses:
    - `200 PortfolioSchema` (see Appendix A)
    - `503 { "error": "Service unavailable" }`
- `POST /api/analyze`
  - Request: AnalyzeRequestSchema (see Appendix A)
  - Responses:
    - `200 AnalyzeResultSchema`
    - `400 { "error": "Validation error", "details": { ... } }`
    - `503 { "error": "External API failure" }`

**Error Schemas & Examples**
```json
// 400 Validation Error
{
  "error": "Validation error",
  "details": { "symbols": "Missing or invalid" }
}
// 401 Unauthorized
{
  "error": "Invalid credentials"
}
// 429 Too Many Requests
{
  "error": "Too many requests"
}
// 503 Service Unavailable
{
  "error": "Service unavailable"
}
```

**Versioning & Deprecation**
- Prefix endpoints with `/v1/`; deprecate old minor versions in headers (`Deprecation: true`, `Sunset: <RFC-1123 date>`)
- Maintain changelog of endpoint changes in API docs

---

### Appendix C: Database Schemas

**Database Table Definitions (PostgreSQL via Alembic migrations)**
```sql
CREATE TABLE users (
  id UUID PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  mfa_secret TEXT,
  created_at TIMESTAMP DEFAULT now()
);
CREATE TABLE ibkr_credentials (
  id UUID PRIMARY KEY,
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,
  account_id TEXT NOT NULL,
  encrypted_payload BYTEA NOT NULL,
  created_at TIMESTAMP DEFAULT now()
);
```

**Sample JSON Payloads**

- Empty Portfolio:
  ```json
  { "positions": [], "netLiquidation": 0.0 }
  ```
- Malformed Input: missing `analysisType` triggers 400 with details
## 3. Technical Design & Implementation Details

### 3.1 Architecture Overview

- **Frontend (SvelteKit SPA):** Responsive UI, session-based auth via HttpOnly cookies, fetches REST endpoints.
- **Backend (FastAPI):** Async endpoints, OpenAPI schema, dependency injection for services.
- **IBKR Integration Module:** Abstract `BrokerClient` base class; `IBKRClient` implements via ib_async (`reqAccountUpdates`, `reqPositions`) or Client Portal REST (`/iserver/account/portfolio`).
- **Database (PostgreSQL):** User profiles, encrypted IBKR credentials.
- **Cache (Redis):** Read-aside caching for snapshots and market data with TTL configuration.
- **Containerization:** Docker Compose for dev, Kubernetes for prod; Nginx proxy for SSL and routing.

### 3.2 IBKR API Integration

**Account Linking & Credentials**
- Store per-user IBKR credentials (username/password, 2FA tokens) encrypted.
- Support multiple IBKR sub-accounts via selection UI.

**Session Management**
- TWS/Gateway: host/port config; auto-retry on disconnect; circuit-breaker after 3 failures.
- Client Portal: OAuth-style login via browser, session token persisted in Redis.

**Data Retrieval & Rate Limits**
- Core methods: `get_portfolio()`, `get_market_snapshot(symbols)`, `get_dividends(symbols)`.
- Rate limiting per user enforced via Redis counters.
- Cache TTL: portfolios 5 s, market quotes 2 s, static contract data 24 h.

**Extensibility**
- Abstract base classes (`MarketDataProvider`, `PortfolioProvider`) for future brokers.

### 3.3 Backend Modules & Flow

**Authentication Service**
- FastAPI dependency for JWT/session validation.
- Passwords hashed with bcrypt; optional TOTP MFA via PyOTP.

**IBKR Connector Service**
- Singleton per user session; dependency-injected.
- Handles login, token refresh, API calls.

**Analysis Engine**
- Pure functions/classes implementing formulas:
  - Put-Call Parity
  - Delta-Adjusted Exposure
  - Portfolio Leverage
  - Discrete dividends: PV(dividends) summed and subtracted from spot term
- Implemented with Pandas for <1,000 rows; vectorized for performance.

**API Routes**
- `GET /api/portfolio`: returns PortfolioSchema
- `POST /api/analyze`: accepts AnalyzeRequestSchema, returns AnalyzeResultSchema
- Circuit-breaker: fallback to last cache, HTTP 503 on persistent IBKR failures


---


## User Journey

1. User logs in with their IBKR account credentials via the frontend (no separate app signup).
2. User completes IBKR authentication (including 2FA/MFA if required by IBKR).
3. User views their portfolio dashboard.
4. User selects symbols or full portfolio for analysis.
5. User reviews analysis results and charts.
6. User can log out or disconnect their IBKR account.

---

### 3.4 Data Models & Schemas


**PortfolioSchema (JSON):**
```json
{
  "positions": [{
    "symbol": "string",           // required, valid ticker symbol
    "quantity": 0,                 // required, integer
    "avgCost": 0.0,                // required, float >= 0
    "currentPrice": 0.0,           // required, float >= 0
    "delta": 0.0,                  // required, float
    "dividendYield": 0.0,          // optional, float >= 0
    "strike": 0,                   // optional, float >= 0 (for options)
    "expiry": "YYYY-MM-DD",       // optional, ISO date (for options)
    "optionType": "PUT|CALL"      // optional, string (for options)
  }],
  "netLiquidation": 0.0           // required, float >= 0
}
```

**Validation Rules:**
- All required fields must be present.
- `quantity` must be an integer.
- `avgCost`, `currentPrice`, `dividendYield`, `strike`, `netLiquidation` must be non-negative numbers.
- `expiry` must be a valid ISO date if present.
- `optionType` must be either "PUT" or "CALL" if present.

**AnalyzeRequestSchema (JSON):**
```json
{
  "symbols": ["string"],           // required, array of valid ticker symbols
  "analysisType": "leverage|impliedRate" // required, string
}
```

**Validation Rules:**
- `symbols` must be a non-empty array of strings.
- `analysisType` must be either "leverage" or "impliedRate".

### 3.5 Caching & Performance

- Redis Read-Aside Cache: Check cache on each request; if miss or stale, fetch and update.
- HTTP Caching Headers: `Cache-Control:max-age=86400` for static data.
- Rate Limiting: 100 requests/minute/user via token bucket.

### 3.6 Frontend & UX

- **Authentication Flow:** Login form posts to `/api/login`; HttpOnly cookie set.
- **Portfolio Dashboard:** Displays positions in table with sortable columns; charts with Recharts.
- **Analysis Page:** User selects symbols or full portfolio; triggers analysis and displays results with interactive graphs.
- **Security:** Input validation in Svelte; server-side re-validation; CSP headers; SameSite cookies.

### 3.7 Security & Compliance

- **TLS Everywhere:** Nginx termination and backend-to-IBKR calls use HTTPS.
- **Secrets Management:** Env variables for IBKR URLs, DB credentials; consider Vault in prod.
- **MFA:** Optional TOTP for app; recommend IBKR MFA.
- **OWASP Top Ten:** Addressed via input sanitization, rate limits, logging, session management.
- **Monitoring:** Prometheus metrics, Grafana dashboards; alerts on error rate > 1%, latency > 500 ms.

---


## 4. AI Implementation Plan & Milestones


Below is a clear, step-by-step list of tasks for AI-driven implementation, prioritized for testable, incremental delivery. Each chunk should be independently verifiable before moving to the next.

**1. IBKR Demo Environment Setup & Connectivity**
   - Add Docker Compose services for IBKR Trader Workstation (TWS) and IB Gateway (official/community images).
   - Configure TWS/IB Gateway with required environment variables (IBKR username, password, trading mode, API port).
   - Document how to obtain and set up IBKR demo/sandbox credentials for local development.
   - Add health checks and logs for TWS/IB Gateway containers.
   - Ensure TWS/IB Gateway containers start before backend and are reachable from FastAPI.
   - Test: Validate TWS/IB Gateway containers are running and accessible from the backend network.

**2. Backend Portfolio Logic & API**
   - Scaffold FastAPI app with health check endpoint and OpenAPI schema generation.
   - Implement BrokerClient abstraction and IBKRClient using ib_async (replace any ib_async/ib_insync usage).
   - Test connectivity from backend to TWS/IB Gateway using ib_async.
   - Refactor tests and mocks to use ib_async.
   - Validate all IBKR integration features (portfolio fetch, account linking, etc.) with ib_async.
   - Integrate Redis for portfolio and market data caching with TTL.
   - Add HTTP caching headers for static data.
   - Implement rate limiting (100 requests/minute/user via token bucket).
   - Implement authentication service: JWT/session-based auth, password hashing (bcrypt), optional TOTP MFA (PyOTP).
   - Use environment variables for all secrets; document required variables.
   - Add security best practices: CSP headers, SameSite cookies, input validation, and rate limiting.
   - Integrate Yahoo Finance or similar for market data and dividend schedules.
   - Add endpoints for market data and dividends as needed.
   - Implement put-call parity, delta-adjusted exposure, and portfolio leverage calculations as pure functions/classes.
   - Add unit tests for all analytics functions.
   - Mock IBKR and market data APIs for integration tests.
   - Validate analytics outputs against sample data.
   - Add unit, integration, and end-to-end tests for backend flows.
   - Ensure ≥90% code coverage for backend.
   - Set up CI/CD pipeline (GitHub Actions or similar) for lint, test, and build.
   - Update documentation and requirements to reflect the new dependency.
   
   Sure! Here’s your detailed `README.md` tailored for building a secure **IB Gateway Docker integration** with **user-specific container sessions**, **read-only API access**, and **frontend-to-backend encrypted credential flow**:

---

# 💹 IB Gateway Per-User Container with Encrypted Credential Flow

This project securely launches a dedicated [IB Gateway Docker](https://github.com/gnzsnz/ib-gateway-docker) container per user for Interactive Brokers' live/paper trading APIs.

It enables:
- Read-only access to user IBKR accounts
- Secure frontend → backend credential transmission (RSA encryption)
- Per-session Docker container deployment
- Docker secrets or temporary files for credentials

---

## 🧱 Architecture Overview

```mermaid
graph LR
Frontend[Frontend UI (React/Vue)]
Backend[Backend Server (Flask/FastAPI)]
Vault[Ephemeral Memory or Docker Secrets]
Docker[User-specific IB Gateway Container]
IBKR[Interactive Brokers API]

Frontend -- Encrypted Credentials --> Backend
Backend -- Decrypt & Store --> Vault
Vault -- Inject into ENV/Secrets --> Docker
Docker -- Connects To --> IBKR
Docker --> Backend --> Frontend
````

---

## 🛠️ Tech Stack

* **Frontend:** React/Vue + RSA Encryption
* **Backend:** Flask or FastAPI + Docker SDK
* **Container:** `ghcr.io/gnzsnz/ib-gateway:stable`
* **Security:** RSA public/private keypair, Docker secrets
* **Networking:** Ports bound to `127.0.0.1`, SSH tunnels optional

---

## ⚙️ Step-by-Step Setup

### 1. 🔐 Generate RSA Keypair

Generate a public/private RSA keypair to encrypt user credentials on the frontend:

```bash
mkdir -p backend/keys
openssl genrsa -out backend/keys/private.pem 2048
openssl rsa -in backend/keys/private.pem -pubout -out backend/keys/public.pem
```

> The **public key** is served via API (`/public-key`). The **private key** stays secure on your backend.

---

### 2. 📦 Backend Setup (FastAPI or Flask)

Set up these API routes:

| Route               | Method | Description                                     |
| ------------------- | ------ | ----------------------------------------------- |
| `/public-key`       | GET    | Returns RSA public key                          |
| `/start-session`    | POST   | Accepts encrypted credentials, launches gateway |
| `/status/:id`       | GET    | Checks IB Gateway container/API health          |
| `/stop-session/:id` | POST   | Stops and cleans up Docker container            |

**Start Session Payload Example:**

```json
{
  "encrypted_credentials": "<base64-rsa-encrypted-json>",
  "trading_mode": "live" | "paper"
}
```

---

### 3. 💻 Frontend Flow

1. Fetch public key from `/public-key`
2. Encrypt credentials using RSA (e.g., with `jsencrypt`, WebCrypto)
3. Send to `/start-session`

```ts
const encrypt = (data, publicKey) => {
  const rsa = new JSEncrypt();
  rsa.setPublicKey(publicKey);
  return rsa.encrypt(JSON.stringify(data));
};
```

---

### 4. 🐳 Docker Compose Template

```yaml
version: "3.8"
services:
  ib-gateway-user123:
    image: ghcr.io/gnzsnz/ib-gateway:stable
    environment:
      READ_ONLY_API: "yes"
      TRADING_MODE: "live"
      TWS_USERID: "user123"
      TWS_PASSWORD_FILE: "/run/secrets/tws_password"
    secrets:
      - tws_password
    volumes:
      - ./secrets:/run/secrets:ro
    ports:
      - "127.0.0.1:4001:4003"  # Live
    networks:
      - user123net
    restart: unless-stopped

secrets:
  tws_password:
    file: ./secrets/user123_password.txt

networks:
  user123net:
```

> Each user has a **dedicated container and isolated Docker network**.

---

### 5. 🔐 Secure Credentials Handling

* Credentials are decrypted **only in memory** or written to:

  * `/run/secrets/tws_password` as a Docker secret, OR
  * Temporary `chmod 600` file removed after startup
* Use `READ_ONLY_API=yes` to prevent any trade actions
* Use `ALLOW_BLIND_TRADING=no` for additional safety

---

### 6. ♻️ Container Session Management

Use Redis or Postgres to track active sessions:

| Field         | Description                  |
| ------------- | ---------------------------- |
| session\_id   | Unique UUID for user session |
| container\_id | Docker container ID          |
| created\_at   | Timestamp                    |
| expires\_at   | Auto-expire timer            |

Cleanup script should:

* Stop stale containers
* Remove secrets/volumes
* Revoke sessions

---

## 🛡️ Security Notes

* All API traffic is HTTPS only
* IB API is **raw TCP, unencrypted**, so ports are bound to `127.0.0.1`
* For remote/clustered setups: use **SSH tunnels** or reverse proxies
* Docker secrets ensure secrets don’t leak in env variables

---

## 📂 Project Structure

```
project-root/
├── backend/
│   ├── main.py            # FastAPI/Flask app
│   ├── crypto.py          # RSA encryption/decryption
│   ├── docker_handler.py  # Manage container lifecycle
│   ├── keys/
│   │   ├── private.pem
│   │   └── public.pem
│   └── secrets/
├── frontend/
│   ├── src/
│   │   └── encrypt.ts
└── docker/
    └── ib-gateway-compose.yml
```

---

## 🧪 Testing

1. Start backend (`uvicorn main:app` or `flask run`)
2. Start frontend (`npm run dev`)
3. Submit IB credentials via frontend
4. Backend decrypts and launches container
5. Use `ib_insync` to query IB Gateway API through `localhost:4001`

---

## ✅ Future Enhancements

* 🔑 Use AWS Secrets Manager or Vault for dynamic secret handling
* 🔁 Auto-restart containers with `AUTO_RESTART_TIME`
* 📈 Connect analytics/logging for session usage
* 🔐 Add optional Two-Factor Auth via `TWOFA_DEVICE`

---

## 🧵 References

* [IB Gateway Docker](https://github.com/gnzsnz/ib-gateway-docker)
* [IB API Documentation](https://interactivebrokers.github.io/)
* [ib\_insync Python SDK](https://ib-insync.readthedocs.io/)


**3. Frontend Implementation & Dashboard**
   - Scaffold SvelteKit app with landing page and IBKR login form.
   - Implement login, logout, and session management in SvelteKit using IBKR credentials only (no separate app signup or password reset flows).
   - Build secure, accessible login/logout UI with clear error messages for invalid IBKR credentials, expired sessions, and MFA prompts.
   - Ensure all forms have client-side and server-side validation (required fields, IBKR username/password, MFA code if required).
   - Display authentication and session state in the UI (user avatar, session expiry countdown, logout button).
   - Add protected routes: restrict access to dashboard and analysis pages unless authenticated.
   - Show loading indicators and error banners for all async auth actions.
   - Ensure accessibility (ARIA labels, keyboard navigation) for all auth-related UI.
   - Implement a dashboard page in SvelteKit that displays the user's IBKR portfolio positions in a sortable, filterable table.
   - Show columns for symbol, quantity, average cost, current price, delta, dividend yield, strike, expiry, option type, and P&L.
   - Add summary widgets for net liquidation value, total leverage, and implied rate.
   - Fetch portfolio data from the backend `/api/portfolio` endpoint, with loading and error states.
   - Allow users to refresh portfolio data manually.
   - Ensure responsive design for desktop and mobile.
   - Implement an analysis page where users can select one or more symbols from their portfolio or search for custom stocks/options.
   - Add a search bar with autocomplete for stocks/options using market data provider (e.g., Yahoo Finance API).
   - Allow users to add searched symbols to the analysis selection.
   - Display selected symbols in a list with the ability to remove them.
   - On submit, call the backend `/api/analyze` endpoint and display results (leverage, implied rate, etc.) in tables and interactive charts (e.g., using Recharts or similar).
   - Show loading indicators and error banners for all async actions.
   - Provide clear validation and feedback for invalid or unsupported symbols.
   - Ensure accessibility and keyboard navigation for all controls.
   - Add tests for dashboard and analysis flows, including search, selection, and result rendering.
   - Add unit, integration, and end-to-end tests (e.g., Playwright for frontend flows).
   - Ensure ≥90% code coverage for frontend.

**4. Monitoring, Deployment & Documentation**
   - Integrate Prometheus metrics and Grafana dashboards.
   - Add error/latency alerting (Slack/PagerDuty).
   - Add deployment scripts for staging and production; implement canary deploy and rollback logic.
   - Update README, API reference, and onboarding docs.

**Dependencies:** Python 3.10+, FastAPI, ib_async, Pandas, Redis, PostgreSQL, SvelteKit, Docker, Kubernetes.

**Dependencies:** Python 3.10+, FastAPI, ib_async, Pandas, Redis, PostgreSQL, SvelteKit, Docker, Kubernetes.

---

## 5. Risks, Open Questions & Future Work

### Risks & Mitigations

| Risk                | Likelihood | Impact | Mitigation                        |
|---------------------|------------|--------|-----------------------------------|
| IBKR Rate Limits    | Medium     | High   | Caching, batching, circuit-breaker|
| Session Failures    | Low        | Medium | Retry logic, user alerts          |
| Compliance Changes  | Low        | High   | Legal review, dynamic disclaimers |
| Data Integrity      | Medium     | High   | Data validation, lineage logging  |

### Open Questions

- IBKR sandbox coverage for deep ITM LEAPs?
- Include margin-based leverage?
- Preferred cloud region for data residency?

### Future Work

- AI-Driven Recommendation Engine
- Broker Abstraction Layer (Alpaca, TD Ameritrade)
- Alerts & Notifications
- Historical Trend Analysis & Time-Series Storage

---

## 6. Documentation & Maintenance

- **Version Control:** GitHub with enforced PR reviews.
- **Changelog:** Top-level with dates, authors, summaries.
- **Onboarding:** README, API Reference, Developer Guide.
- **Standards:** Markdown lint, alt-text for images, semantic HTML.
- **Maintenance Schedule:** Quarterly dependency audit, annual security review, CI checks (spell, link validation).

---

## 7. Detailed Additions for Claude Code Implementation

Below are the expanded details under each category to fully guide an automated code generation process.

### 7.1 Diagrams & Visuals

**Sequence Diagrams**
- Login Flow: User → Svelte SPA → POST /api/login → Backend Auth Service → Issue JWT/Session → Response → Cookie set.
- Data Fetch Flow: User → Svelte SPA → GET /api/portfolio → Auth middleware → IBKR Connector Service → Redis Cache check → IBKR API call (if miss) → Cache write → Response payload.
- Analysis Flow: User selects symbols → POST /api/analyze → Analysis Engine computes metrics → Response with JSON and chart metadata.

**Component & Deployment Diagram**
- Illustrate frontend, backend, Redis, PostgreSQL, Nginx reverse proxy, Docker host nodes, Kubernetes pods, load balancer, and service mesh connections.

**Entity-Relationship (ER) Diagram**
- User (id PK, email, password_hash, mfa_secret, created_at)
- IBKR_Credentials (id PK, user_id FK, account_id, encrypted_payload, created_at)
- Portfolio_Snapshot (id PK, user_id FK, data JSON, timestamp)
- Analysis_Request (id PK, user_id FK, request_payload JSON, result_payload JSON, created_at)
- Relationships: User 1─* IBKR_Credentials; User 1─* Portfolio_Snapshot; User 1─* Analysis_Request


---

### 7.2 Detailed API Specifications


**OpenAPI/Swagger**

- `POST /api/login`
  - Request: `{ email: string, password: string }`
  - Responses:
    - `200 { "success": true }`
    - `401 { "error": "Invalid credentials" }`
    - `429 { "error": "Too many requests" }`
- `GET /api/portfolio`
  - Auth: Bearer JWT or session cookie
  - Responses:
    - `200 PortfolioSchema`
    - `503 { "error": "Service unavailable" }`
- `POST /api/analyze`
  - Request: AnalyzeRequestSchema
  - Responses:
    - `200 AnalyzeResultSchema`
    - `400 { "error": "Validation error", "details": { ... } }`
    - `503 { "error": "External API failure" }`

**Error Schemas & Examples**
```json
// 400 Validation Error
{
  "error": "Validation error",
  "details": { "symbols": "Missing or invalid" }
}
// 401 Unauthorized
{
  "error": "Invalid credentials"
}
// 429 Too Many Requests
{
  "error": "Too many requests"
}
// 503 Service Unavailable
{
  "error": "Service unavailable"
}
```

**Versioning & Deprecation**
- Prefix endpoints with `/v1/`; deprecate old minor versions in headers (`Deprecation: true`, `Sunset: <RFC-1123 date>`)
- Maintain changelog of endpoint changes in API docs

### 7.3 Data Model & Schema Details

**Database Table Definitions (PostgreSQL via Alembic migrations)**
```sql
CREATE TABLE users (
  id UUID PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  mfa_secret TEXT,
  created_at TIMESTAMP DEFAULT now()
);
CREATE TABLE ibkr_credentials (
  id UUID PRIMARY KEY,
### 3.4 Data Models & Schemas (moved to Appendix A)
  account_id TEXT NOT NULL,
  encrypted_payload BYTEA NOT NULL,
  created_at TIMESTAMP DEFAULT now()
);
```

**Sample JSON Payloads**

- Empty Portfolio:
  ```json
  { "positions": [], "netLiquidation": 0.0 }
  ```
- Malformed Input: missing `analysisType` triggers 400 with details


---

## Testing & Local Development

- To run tests locally:
  1. Copy `.env.example` to `.env.local` and fill in dummy/test values.
  2. Start services: `docker-compose -f docker-compose.dev.yml up`
  3. Run backend tests: `pytest`
  4. Run frontend tests: `npm run test` (SvelteKit)
- Mock IBKR/Yahoo APIs using fixtures or a mock server (see `/tests/mocks/`).
- Example test data is provided in `/tests/data/`.

---

## Deployment & Operations

- **Environments:** dev, staging, prod. Each has separate DB, Redis, and secrets.
- **Secrets Rotation:** Use environment variables and rotate secrets monthly or on compromise.
- **Rollback:** Triggered by failed health checks or high error rates. Use `kubectl rollout undo` for Kubernetes.
- **Deployment:** CI/CD pipeline builds and deploys to each environment. Canary deploys for production.

---

## Monitoring & Observability

- **Metrics:** Request rates, error rates, latency, resource usage (Prometheus)
- **Dashboards:** Grafana dashboards for API and system health
- **Logs:** Structured JSON logs, aggregated via ELK or similar
- **Alerting:** Slack/PagerDuty for error rate >1%, latency >500ms

---

## API Rate Limits

| Endpoint             | Limit (per user)         |
|----------------------|-------------------------|
| POST /api/login      | 10 requests/minute      |
| GET /api/portfolio   | 60 requests/minute      |
| POST /api/analyze    | 30 requests/minute      |

---


## Frontend Architecture

- **Component Tree:**
  - App
    - Auth (IBKR Login)
    - Dashboard (Portfolio Table, Charts)
    - Analysis (Symbol Selector, Results, Graphs)
    - Settings (IBKR Account Linking/Disconnect)
- **State Management:** Svelte stores for session, portfolio, and analysis state
- **Routing:** SvelteKit file-based routing
- **Validation:** Client-side and server-side validation for all IBKR login and analysis forms
### 3.5 Caching & Performance (moved to Appendix A)

---

### Appendix A: Data Models & Validation

**PortfolioSchema (JSON):**
```json
{
  "positions": [{
    "symbol": "string",           // required, valid ticker symbol
    "quantity": 0,                 // required, integer
    "avgCost": 0.0,                // required, float >= 0
    "currentPrice": 0.0,           // required, float >= 0
    "delta": 0.0,                  // required, float
    "dividendYield": 0.0,          // optional, float >= 0
    "strike": 0,                   // optional, float >= 0 (for options)
    "expiry": "YYYY-MM-DD",       // optional, ISO date (for options)
    "optionType": "PUT|CALL"      // optional, string (for options)
  }],
  "netLiquidation": 0.0           // required, float >= 0
}
```

**Validation Rules:**
- All required fields must be present.
- `quantity` must be an integer.
- `avgCost`, `currentPrice`, `dividendYield`, `strike`, `netLiquidation` must be non-negative numbers.
- `expiry` must be a valid ISO date if present.
- `optionType` must be either "PUT" or "CALL" if present.

**AnalyzeRequestSchema (JSON):**
```json
{
  "symbols": ["string"],           // required, array of valid ticker symbols
  "analysisType": "leverage|impliedRate" // required, string
}
```

**Validation Rules:**
- `symbols` must be a non-empty array of strings.
- `analysisType` must be either "leverage" or "impliedRate".

---

## Security Threat Model

| Threat                        | Mitigation                                    |
- [Appendix A: Data Models & Validation](#appendix-a-data-models--validation)
- [Appendix B: API Specifications](#appendix-b-api-specifications)
- [Appendix C: Database Schemas](#appendix-c-database-schemas)
|-------------------------------|-----------------------------------------------|
| Credential theft              | Encrypted storage, HTTPS, MFA, rate limiting  |
| API abuse (DoS, brute force)  | Rate limiting, circuit breaker, monitoring    |
| Data leakage                  | Access controls, audit logging, encryption    |
| XSS/CSRF                      | CSP headers, SameSite cookies, input validation|
| Supply chain attacks          | Dependency pinning, regular audits            |


**CI/CD Pipeline**
- Build: On PR merge, run docker build for frontend and backend images
- Test: Execute pytest suite, Playwright e2e tests
- Deploy: Canary deploy to staging; smoke tests; promote to production
- Branching: main, develop, feature branches; GitFlow model
- Rollback: Automated rollback on failed health checks; use Kubernetes `kubectl rollout undo`

**Monitoring & Alerting**
- Metrics: Request rates, error rates, latencies via Prometheus
- Thresholds: > 5% 5xx errors, latency > 500 ms (90p) triggers alerts
- Notification: Slack channel & PagerDuty on-call
- Runbook: Steps to investigate, restart pods, clear cache, inspect logs

### 7.5 Performance & Testing Plans

- **Load & Stress Testing:** Tools: Locust/Gatling simulating ≥ 100 concurrent users
- **Throughput target:** ≥ 200 RPS with p95 latency < 300 ms
- **Service Level Objectives (SLOs):** Uptime ≥ 99.9%; error budget 0.1% monthly
- **Test Coverage:** Unit tests ≥ 90% coverage; integration tests for all API routes; e2e tests for core flows

### 7.6 Security & Compliance Additions

- **Data Retention & Deletion:** Purge portfolio snapshots and analysis requests older than 12 months
- **User endpoints:** Provide user endpoints to request data deletion (compliance with GDPR/PDPA)
- **Penetration Testing & Vulnerability Scanning:** Quarterly pen tests via third-party; weekly automated SAST/DAST scans (e.g. OWASP ZAP); track remediation in Jira, SLA for fixes ≤ 30 days
- **Disaster Recovery:** Daily backups of PostgreSQL and Redis snapshots to S3; RPO (Recovery Point Objective): 24 h; RTO (Recovery Time Objective): 4 h; runbook to restore DB from S3, rehydrate cache, restart services

### 7.7 Developer Environment & Standards

- **Local Setup:**
  - Clone repo, copy `.env.example` to `.env.local`, set dummy IBKR sandbox credentials
  - `docker-compose -f docker-compose.dev.yml up`; seed DB with `scripts/seed.sh`
- **Editor configs:** ESLint + Prettier for JS; Black + isort for Python; VSCode settings recommended
- **Coding Guidelines:** Python: PEP8, type hints enforced by mypy; commit messages: Conventional Commits spec
- **Linting:** pre-commit hooks for flake8, black, eslint
- **Dependency Management:** Pin dependencies in `requirements.txt` and `package.json`; monthly dependency review; use Dependabot for PRs