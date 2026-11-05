# Upstream yandex-tracker-mcp + local issue_download_attachment tool.
# Rebuild after upstream updates: docker compose -f docker-compose-yandex.yml build --pull yandex-tracker-mcp
FROM ghcr.io/aikts/yandex-tracker-mcp:latest

USER root
COPY attachment_download.py /code/mcp_tracker/mcp/tools/attachment_download.py
COPY patch_register.py /tmp/patch_register.py
RUN python /tmp/patch_register.py \
    && rm /tmp/patch_register.py \
    && python -c "import mcp_tracker.mcp.tools"
USER nonroot
