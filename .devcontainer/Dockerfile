FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

ARG INSTALL_1PASSWORD=false
# Desktop integrations require a graphical session in this container.
RUN if [ "$INSTALL_1PASSWORD" = true ]; then \
        set -eu; \
        test "$(dpkg --print-architecture)" = amd64; \
        curl -fsSL https://downloads.1password.com/linux/keys/1password.asc -o /tmp/1password.asc; \
        gpg --dearmor -o /usr/share/keyrings/1password.gpg /tmp/1password.asc; \
        echo 'deb [arch=amd64 signed-by=/usr/share/keyrings/1password.gpg] https://downloads.1password.com/linux/debian/amd64 stable main' > /etc/apt/sources.list.d/1password.list; \
        apt-get update; \
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends 1password; \
        command -v 1password-mcp; \
        getent group onepassword-mcp; \
        apt-get clean; \
    fi
