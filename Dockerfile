FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt .
RUN pip install -r requirements.txt "uvicorn[standard]" \
 && (pip install qiskit-iqm || echo "IQM hardware backend not installed; the app still runs without it")
COPY . .
# Keys come from environment variables, never the image: GROQ_API_KEY, GEMINI_API_KEY, OPENALEX_API_KEY, IQM_API_KEY ...
# runs/ holds the SQLite database and saved runs: mount a volume at /app/runs. One process only (SQLite).
RUN mkdir -p /app/runs /app/.cache
EXPOSE 8000
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
