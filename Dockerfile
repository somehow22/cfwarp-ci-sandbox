# syntax=docker/dockerfile:1

ARG ALPINE_VERSION=3.23
FROM rust:1-alpine${ALPINE_VERSION} AS builder
ARG TARGETARCH
ARG VERSION=dev

RUN apk add --no-cache clang clang-libclang cmake g++ git linux-headers make musl-dev perl pkgconfig
WORKDIR /build
COPY Cargo.toml Cargo.lock ./
COPY crates ./crates
RUN --mount=type=cache,id=cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=cargo-target-alpine-${TARGETARCH},target=/build/target \
    LIBCLANG_PATH="$(dirname "$(find /usr/lib -name 'libclang.so*' | head -n 1)")" \
    RUSTFLAGS="-C target-feature=-crt-static" CFWARP_BUILD_VERSION="${VERSION}" \
    cargo build --release --locked --bin cfwarp && \
    install -D -m 0755 /build/target/release/cfwarp /out/bin/cfwarp && \
    ln -s cfwarp /out/bin/cfwarpctl && \
    ln -s cfwarp /out/bin/cfwarp-direct-healthcheck

FROM alpine:${ALPINE_VERSION}

RUN apk add --no-cache ca-certificates libgcc libstdc++ && \
    addgroup -g 65532 cfwarp && adduser -D -H -u 65532 -G cfwarp cfwarp && \
    install -d -o 65532 -g 65532 -m 0750 /var/lib/cfwarp /run/egress-providers /run/cfwarp

ENV HOME=/var/lib/cfwarp \
    CFWARP_STATE_DIR=/var/lib/cfwarp \
    CFWARP_REGISTER_ON_START=1

COPY --from=builder /out/bin/ /usr/local/bin/

EXPOSE 1080
HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
    CMD ["/usr/local/bin/cfwarp-direct-healthcheck"]
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/cfwarp"]
CMD ["run"]
