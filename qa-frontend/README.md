# NIVARAN AI V4.0 — Internal Functional QA

This is an isolated browser acceptance interface. It does not modify the production frontend.

## Start

```powershell
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified"
powershell -ExecutionPolicy Bypass -File scripts\start_qa.ps1
```

Open `http://127.0.0.1:5174`.

## Stop

```powershell
powershell -ExecutionPolicy Bypass -File scripts\stop_qa.ps1
```

## Verified backend

- Backend: `http://127.0.0.1:8001`
- Swagger: `http://127.0.0.1:8001/docs`
- API base is configurable in the QA header.

The browser sends bearer access tokens only. It never performs a client-side role switch.
Staff accounts must be provisioned through the authorized backend workflow.
