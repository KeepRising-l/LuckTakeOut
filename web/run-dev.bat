@echo off
cd /d "%~dp0"
echo Starting 3 Vite dev servers (requires Django backend on port 8091)...
echo   Customer H5 : http://localhost:5173
echo   Merchant Web: http://localhost:5174
echo   Rider H5    : http://localhost:5175
npm run dev
