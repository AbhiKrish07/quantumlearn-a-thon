FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt uvicorn[standard]
COPY . .
# Keys come from the environment (never baked into the image): GROQ_API_KEY, GEMINI_API_KEY, OPENALEX_API_KEY, QRA_ACCESS_KEY ...
# runs/ holds the SQLite database and saved runs: mount a volume there. One process only (SQLite); see STATUS.md for scale limits.
VOLUME /app/runs
EXPOSE 8000
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
