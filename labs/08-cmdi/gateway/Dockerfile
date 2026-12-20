FROM python:3.13-slim
WORKDIR /gateway
COPY gateway.py .
RUN useradd --no-create-home gateway
USER gateway
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8008
CMD ["python", "gateway.py"]
