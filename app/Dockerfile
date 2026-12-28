FROM python:3.13-slim
WORKDIR /srv
LABEL projekt=fraganils-test
COPY app/requirements.txt app/requirements.txt
RUN pip install --no-cache-dir -r app/requirements.txt
COPY kallkod kallkod
COPY scripts scripts
COPY app app
RUN useradd -u 10001 appen && mkdir /data && chown appen /data
USER appen
ENV DATA=/data PYTHONUNBUFFERED=1
EXPOSE 8000
# En process räcker, och låset som skyddar sparandet förutsätter det.
CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "1", "--threads", "8", "--timeout", "120", "app.server:app"]
