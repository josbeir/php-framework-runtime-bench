FROM rust:1.99.1@sha256:8a4e90c7946b74626488b1446f712c0fe0ed1a596cbd3d871684bc9c5433ae07 AS build
WORKDIR /app
COPY laravel-rust/ /app/
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/app/target \
    cargo build --release --locked \
    && cp target/release/chirper-laravel-rust /usr/local/bin/chirper-laravel-rust
RUN awk -F '"' '$0 == "name = \"laravel-rust\"" { getline; version = $2; matches++ } END { if (matches != 1 || version == "") exit 1; print version }' \
    Cargo.lock > /tmp/laravel-rust-version

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 AS caddy

FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libssl3t64 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /usr/local/bin/chirper-laravel-rust /usr/local/bin/
COPY --from=build /tmp/laravel-rust-version /usr/local/share/chirper-framework-version
COPY --from=caddy /usr/bin/caddy /usr/local/bin/
COPY docker/Caddyfile.rust /etc/caddy/Caddyfile
COPY --chmod=755 docker/start-rust /usr/local/bin/start-chirper
CMD ["/usr/local/bin/start-chirper"]
