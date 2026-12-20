FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python-is-python3 git make g++ && rm -rf /var/lib/apt/lists/*
WORKDIR /work
USER 1000:1000
