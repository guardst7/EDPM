The "Allow Mock Fallback" toggle in the UI is currently broken. It is supposed to switch the backend database monitoring engine between fetching live metrics and utilizing the simulated mock data generator. 

Before modifying any application source code, you must perform a comprehensive review of the architecture and generate a formal proposal document named exactly: BugFix_20260706_255p.md

Use the following investigation guidelines to accelerate your analysis:

### 1. Analysis Phase (Trace the Bug)
Inspect the codebase and trace the complete end-to-end flow of the `allow_mock_fallback` setting:
- **Frontend Input:** Inspect the `<input type="checkbox">` event handler in `frontend/index.html`. Is it properly sending the payload as a JSON boolean, and is it hitting the correct `POST` endpoint?
- **Backend Router:** Check the FastAPI router handling `POST .../api/settings` (or the respective configurations endpoint). Verify that it properly binds the payload to a Pydantic schema and updates the runtime configuration state.
- **Data Collection Loop:** Verify where the background worker loops or API routes fetch database telemetry. Ensure they actually read the live value of `allow_mock_fallback` to decide whether to poll real dynamic management views (DMVs) or return fake data.

### 2. Proposal Generation Phase (Write the Doc)
Once you have located the breakdown, write the `BugFix_20260706_255p.md` file in the project directory. The proposal must contain:
1. **The Problem:** Outline why the `allow_mock_fallback` toggle is currently failing. Cite the exact files, state handlers, or endpoints where the data flow breaks down based on your analysis.
2. **Technical Details of the Proposed Fix:** Detail the changes required across your Pydantic schemas, routing functions, and components so that:
   - Toggling the checkbox immediately sends a valid network request updating the backend state without race conditions.
   - The telemetry engine strictly obeys the flag (serving simulated metrics when true, trying real engines when false).
3. **Step-by-Step Implementation & Validation Plan:** Provide a numbered list of execution steps. Include a final validation step to create a standalone Python test script (e.g., `test_mock_fallback.py`) using `httpx` or FastAPI's `TestClient` to programmatically assert that the toggle successfully changes the data engine outputs between mock and live modes.

### Instructions for Cline:
Do NOT modify or overwrite any application source code files yet. Perform your discovery, create the `BugFix_20260706_255p.md` document, and then completely stop and wait for my explicit approval to implement it.
