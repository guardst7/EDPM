```markdown

\# SPEC.md — EDPM Interface Specifications \& Core API Contracts



This technical specification outlines API contracts, payload models, mock testing instructions, and UI visualization schemas.



\## 1. REST API Routing Contracts



\### 1.1 `GET /api/v1/profiles`

\* \*\*Description:\*\* Retrieves all target instances stored in the configuration layer.

\* \*\*Response Status:\*\* `200 OK`

\* \*\*Response Body Template:\*\*

```json

\[

&#x20; {

&#x20;   "id": "srv\_mssql\_prod\_01",

&#x20;   "name": "Production Core MS SQL",

&#x20;   "engine": "mssql",

&#x20;   "host": "10.0.4.15",

&#x20;   "port": 1433,

&#x20;   "status": "ONLINE"

&#x20; }

]



1.2 POST /api/v1/profiles

&#x09;- Description: Registers a new database profile or overrides an existing asset configuration.

&#x09;- Payload Ingestion Layout:

&#x09;	{

&#x20; 		"name": "Analytics Replica",

&#x20; 		"engine": "mysql",

&#x20; 		"host": "10.0.6.22",

&#x20; 		"port": 3306,

&#x20; 		"username": "edpm\_monitor",

&#x20; 		"password": "SecretEncryptedPasswordString"

&#x09;	}

&#x09;- Response Status: 201 Created on successful profile creation; 422 Unprocessable Entity if inputs are malformed.



1.3 GET /api/v1/metrics/historical/{profile\_id}

&#x09;- Description: Parses historical text files over a time window to generate chart datasets.



&#x09;- URL Query Parameters: ?start=2026-07-04T00:00:00Z\&end=2026-07-04T23:59:59Z



&#x09;- Response Status: 200 OK / 404 Not Found if the profile ID doesn't match an active record.



2\. Frontend Layout \& Visualization Component Contracts



The UI must render as a responsive grid layout using pure semantic HTML5 constructs, managed dynamically by native JavaScript ES6 modules.



2.1 Storage Optimization Panel (Chart.js Implementations)



&#x09;- Visual Component 1 (Line Plotter): Charts data size patterns over time. The x-axis scales timestamp strings, while the primary y-axis tracks file sizes in megabytes. It plots two lines: Data File Geometry (.mdf/.ndf) against Transaction Log tracking arrays (.ldf).



&#x09;- Visual Component 2 (Horizontal Stacked Bar): Tracks real-time log truncation states. The chart dynamically groups and color-codes active logs by their log\_reuse\_wait\_desc status tags (LOG\_BACKUP appears in yellow, NOTHING in safe green, and ACTIVE\_TRANSACTION in critical red).



2.2 Live Activity Telemetry Console



&#x09;- Displays system performance states directly onto individual real-time line charts (CPU metrics, memory loads, active locks, and user connection states).



&#x09;- Updates on data-fetching cycles driven by background setInterval timers synchronized with the API's Tier 1 and Tier 2 loops.



3\. Automated Testing Blueprint



All test suites use pytest and execute entirely within isolated mock boundaries.



3.1 Isolated Driver Telemetry Mocks (backend/tests/test\_collectors.py)



&#x09;- Drivers are verified via explicit mock objects using unittest.mock.



&#x09;- Tests must intercept internal fetch modules and substitute static dataset values (e.g., simulating a low Page Life Expectancy threshold drop down to 180 seconds or a high active connection limit spike).



&#x09;- Validation Rule: The tests verify that driver modules parse inputs properly and convert database results into system-independent metrics without throwing unhandled exceptions.



3.2 Purger Lifecycles Testing (backend/tests/test\_purger.py)



&#x09;- The test harness handles file-writing routines to inject old dummy items (e.g., files with mock calendar dates matching 2020-01-20\_metrics.csv) directly into the target execution folder.



&#x09;- Validation Rule: Fire the purge task routine and verify via explicit file checks that all records older than the target RETENTION\_DAYS threshold are purged, while keeping fresh operational items intact.



\---



Now both files are directly inside your local environment\[cite: 3]. You can open up your AI agent panel inside VS Code, type \*"Read ARCHITECTURE.md and SPEC.md in this folder and let's begin implementing the application structure,"\* and let it take over from there\[cite: 3]!

















