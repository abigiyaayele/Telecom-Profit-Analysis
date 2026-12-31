FROM python:3.12-slim

WORKDIR /app
RUN useradd --create-home appuser

COPY requirements.lock pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.lock

COPY src src
COPY app app
COPY reports/tellco reports/tellco
RUN touch README.md && pip install --no-cache-dir --no-deps -e .

USER appuser
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8501/_stcore/health')"

CMD ["streamlit", "run", "app/dashboard.py", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
