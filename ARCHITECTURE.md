\# ARCHITECTURE.md — Enterprise Database Performance Monitor (EDPM)



This document maps out the core backend engine design, asynchronous task loops, data schemas, and the operational flow of the EDPM agentless collector.



\## 1. Directory Topology \& Scaffolding

The application must maintain a strict, decoupled boundary between the Python 3.x FastAPI backend and the Vanilla JS frontend.



```text

edpm\_workspace/

├── ARCHITECTURE.md          # This file (The AI agent's development master plan)

├── SPEC.md                  # Interface Specifications \& Core API Contracts

├── backend/

│   ├── app/

│   │   ├── \_\_init\_\_.py

│   │   ├── main.py          # FastAPI entrance framework, lifecycle mounts, and API router

│   │   ├── config.py        # Centralized system configurations \& ENV parsers

│   │   ├── core/

│   │   │   ├── \_\_init\_\_.py

│   │   │   ├── scheduler.py # Async task pool loop managers (APScheduler layer)

│   │   │   └── purger.py    # Daily asynchronous flat-file data retention daemon

│   │   ├── collectors/

│   │   │   ├── \_\_init\_\_.py

│   │   │   ├── base.py      # Abstract Base Collector class defining common pipeline interfaces

│   │   │   ├── mssql.py     # Microsoft SQL Server DMV collection driver

│   │   │   ├── mysql.py     # MySQL Global Status collection driver

│   │   │   └── postgres.py  # PostgreSQL Statistics collection driver

│   └── tests/

│       ├── \_\_init\_\_.py

│       ├── conftest.py      # Pytest shared application fixtures \& configuration hooks

│       ├── test\_api.py      # REST endpoint state routing test validation suite

│       ├── test\_collectors.py # Driver mock telemetry isolation verification suite

│       └── test\_purger.py   # Daily file lifecycle rotation validation sequence

└── frontend/

&#x20;   ├── index.html           # Main SPA layout with layout panes and Chart.js mounts

&#x20;   ├── styles.css           # Semantic layout adjustments with default DBA dark mode variables

&#x20;   └── app.js               # Frontend controller, async fetch orchestration, and Chart.js renderers



2\. Dynamic Management Core \& Native QueriesTo enforce ultra-low runtime overhead on target systems ($< 1\\%$), all tracking scripts must query system memory tables or cached global indicators.

2.1 Microsoft SQL Server (Non-Blocking Native DMVs)

Every collector session touching an MS SQL Server target instance MUST execute 

SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED; 

immediately upon opening the connection to prevent read-locking production queries.



Query A: Instance Inventory, Lifecycle, \& Version Status



SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT 

&#x20;   CAST(SERVERPROPERTY('MachineName') AS VARCHAR(100)) AS HostMachine,

&#x20;   CAST(SERVERPROPERTY('ServerName') AS VARCHAR(100)) AS InstanceName,

&#x20;   CAST(SERVERPROPERTY('Edition') AS VARCHAR(100)) AS Edition,

&#x20;   CAST(SERVERPROPERTY('ProductVersion') AS VARCHAR(50)) AS ProductVersion,

&#x20;   CAST(SERVERPROPERTY('ProductLevel') AS VARCHAR(50)) AS ProductLevel,

&#x20;   @@VERSION AS DetailedVersion;



Query B: Storage Profiles \& Database File Geometry



SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT 

&#x20;   db\_name(database\_id) AS DatabaseName,

&#x20;   name AS LogicalFileName,

&#x20;   type\_desc AS FileType,

&#x20;   (size \* 8) / 1024 AS AllocatedSizeMB,

&#x20;   physical\_name AS PhysicalPath

FROM sys.master\_files;



Query C: Transaction Log Reuse Impediment State



SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT 

&#x20;   name AS DatabaseName,

&#x20;   log\_reuse\_wait\_desc AS LogReuseWaitStatus

FROM sys.databases;



Query D: Disaster Recovery \& Backup Checkpoints



SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

WITH BackupCTE AS (

&#x20;   SELECT 

&#x20;       database\_name,

&#x20;       type,

&#x20;       backup\_finish\_date,

&#x20;       ROW\_NUMBER() OVER(PARTITION BY database\_name, type ORDER BY backup\_finish\_date DESC) as rk

&#x20;   FROM msdb.dbo.backupset

)

SELECT 

&#x20;   d.name AS DatabaseName,

&#x20;   MAX(CASE WHEN b.type = 'D' THEN b.backup\_finish\_date END) AS LastFullBackup,

&#x20;   MAX(CASE WHEN b.type = 'L' THEN b.backup\_finish\_date END) AS LastLogBackup

FROM sys.databases d

LEFT JOIN BackupCTE b ON d.name = b.database\_name AND b.rk = 1

GROUP BY d.name;



Query E: Active Sessions \& Head Blocker Tree Detection



SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT 

&#x20;   r.session\_id AS SPID,

&#x20;   r.status AS Status,

&#x20;   s.login\_name AS LoginName,

&#x20;   s.host\_name AS HostName,

&#x20;   db\_name(r.database\_id) AS TargetDatabase,

&#x20;   r.blocking\_session\_id AS BlockingSPID,

&#x20;   SUBSTRING(st.text, (r.statement\_start\_offset/2)+1, 

&#x20;       ((CASE r.statement\_end\_offset WHEN -1 THEN DATALENGTH(st.text) ELSE r.statement\_end\_offset END - r.statement\_start\_offset)/2) + 1) AS ExecutingQuery

FROM sys.dm\_exec\_requests r

JOIN sys.dm\_exec\_sessions s ON r.session\_id = s.session\_id

CROSS APPLY sys.dm\_exec\_sql\_text(r.sql\_handle) st;



3\. High-Performance Storage Architecture \& File Structures



Metrics are logged cleanly using plain text files. This bypasses structural dependencies on intermediate database engines.



3.1 Metric Stream Output ({YYYY-MM-DD}\_metrics.csv)



Columns are strictly defined to guarantee seamless historical loading for Chart.js inputs:



timestamp,profile\_id,cpu\_utilization,memory\_pct,active\_connections,buffer\_cache\_hit\_ratio,page\_life\_expectancy

2026-07-04T00:01:00Z,srv\_mssql\_prod\_01,14.2,68.4,142,99.8,4210

2026-07-04T00:02:00Z,srv\_mssql\_prod\_01,18.7,68.5,145,99.8,4150



3.2 Expensive Query Pipeline Output ({YYYY-MM-DD}\_expensive\_queries.jsonl)



Appended line-by-line as strict JSON Lines to ensure optimal, lightweight read performance:



{"timestamp": "2026-07-04T00:05:00Z", "profile\_id": "srv\_mssql\_prod\_01", "execution\_count": 412, "cpu\_time\_ms": 12450, "logical\_reads": 89410, "query\_text": "SELECT \* FROM Orders WHERE Status = 'PENDING' ORDER BY CreatedDate DESC"}



4\. Multi-Server Connection Lifecycle Design



To execute tasks safely across hundreds of profiles without UI lagging or connection blockades:



1. Asynchronous Connection Workers: The system provisions connection instances via standard async driver packages (asyncpg for Postgres, aiomysql for MySQL, and an async-wrapped context connection link for MS SQL Server).

2\. Dynamic Intervals Matrix:

&#x09;- Tier 1 (Fast Loop: 10s - 30s): Pings, connection totals, live active sessions.

&#x09;- Tier 2 (Telemetry Loop: 60s - 300s): Caches, deltas, system wait states.

&#x09;- Tier 3 (Inventory Loop: 1 Hour - 24 Hours): Storage footprints, file geometry configurations, backup intervals.



3\. Graceful Isolation Protections: When execution thresholds trip a hard time limit ($\\le 3$ seconds), the asynchronous routine fires a terminal connection break, safely recording a timeout error rather than exhausting resources on the backend host.







































