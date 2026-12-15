# One image per language, all sharing the same supervisor. Built by `make images`.

FROM debian:bookworm-slim AS runner
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
COPY runner.c /
# Static: one binary that works in every image below.
RUN gcc -O2 -Wall -Wextra -Werror -static -o /runner /runner.c

FROM python:3.12-slim-bookworm AS python
COPY --from=runner /runner /usr/local/bin/runner

FROM debian:bookworm-slim AS cpp
RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*
COPY --from=runner /runner /usr/local/bin/runner

FROM eclipse-temurin:21-jdk-jammy AS java
COPY --from=runner /runner /usr/local/bin/runner
