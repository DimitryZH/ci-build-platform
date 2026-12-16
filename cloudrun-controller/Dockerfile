# -------- Terraform stage --------
FROM hashicorp/terraform:1.8.1 AS terraform

# -------- Runtime stage --------
FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Copy terraform binary only
COPY --from=terraform /bin/terraform /usr/local/bin/terraform

WORKDIR /workspace

COPY cloudrun-controller/app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY cloudrun-controller/app ./app
# Allowlist only the runner root. Platform/bootstrap configuration cannot ship.
COPY terraform/runner/*.tf ./terraform/runner/
COPY terraform/runner/.terraform.lock.hcl ./terraform/runner/
COPY runner/startup-script.sh ./runner/startup-script.sh

# Warm the pinned Linux provider without accessing any backend or credentials.
RUN terraform -chdir=/workspace/terraform/runner init -backend=false -input=false -lockfile=readonly

RUN useradd --system --create-home controller && chown -R controller:controller /workspace
USER controller

CMD ["gunicorn", "--chdir", "/workspace/app", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "1", "--timeout", "840", "--graceful-timeout", "10", "app:app"]
