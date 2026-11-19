@echo off
cd /d "%~dp0"

if not defined LLM_API_KEY (
  if exist llm_key.txt (
    set /p LLM_API_KEY=<llm_key.txt
  )
)

if not defined LLM_MODEL set LLM_MODEL=deepseek-v4.1-flash
if not defined LLM_BASE_URL set LLM_BASE_URL=https://rayagent.cloud:2026/v1

echo LLM_MODEL=%LLM_MODEL%
echo LLM_BASE_URL=%LLM_BASE_URL%
if defined LLM_API_KEY (echo LLM_API_KEY=[Configured]) else (echo LLM_API_KEY=[Mock Mode])

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" manage.py runserver 8091
) else (
  python manage.py runserver 8091
)
