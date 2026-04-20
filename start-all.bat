Copy

@echo off
echo.
echo ============================================================
echo  Starting all MCP containers...
echo ============================================================
echo.
 
cd /d "%~dp0"
 
echo [1/3] 1C MCP...
docker compose -f docker-compose-1c.yml --env-file .env up -d
if %errorlevel% neq 0 goto error
 
echo.
echo [2/3] Yandex MCP...
docker compose -f docker-compose-yandex.yml --env-file .env up -d
if %errorlevel% neq 0 goto error
 
echo.
echo [3/3] GitLab MCP...
docker compose -f docker-compose-gitlab.yml --env-file .env up -d
if %errorlevel% neq 0 goto error
 
echo.
echo ============================================================
echo  All containers started!
echo ============================================================
echo.
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo.
pause
exit /b 0
 
:error
echo.
echo ERROR! See output above.
echo.
pause
exit /b 1