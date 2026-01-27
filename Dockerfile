FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY *.py .

# Create config directory
RUN mkdir -p /config

# Expose port
EXPOSE 7850

# Run dashboard
CMD ["python", "dashboard.py"]
