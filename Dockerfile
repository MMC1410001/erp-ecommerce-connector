# 1. Use a slim Python base image for minimal footprint
FROM python:3.10-slim

# 2. Define the working directory
WORKDIR /app

# 3. Copy the requirements file first to optimize build caching
COPY requirements.txt .

# 4. Install dependencies without pip cache to save space
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the rest of the application code into the container
COPY . .

# 6. Expose the default FastAPI port
EXPOSE 8008

# 7. Run the FastAPI app
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8008"]
