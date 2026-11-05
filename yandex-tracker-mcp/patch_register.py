"""Build-time patch: register the local attachment download tool in upstream tools/__init__.py.

Fails the image build when the upstream anchors are gone, so an upstream change is
noticed instead of silently dropping the tool.
"""

import sys
from pathlib import Path

INIT = Path("/code/mcp_tracker/mcp/tools/__init__.py")

IMPORT_ANCHOR = "from mcp_tracker.mcp.tools.issue_read import register_issue_read_tools\n"
IMPORT_LINE = (
    "from mcp_tracker.mcp.tools.attachment_download import register_attachment_download_tools\n"
)
CALL_ANCHOR = "    register_issue_read_tools(settings, mcp)\n"
CALL_LINE = "    register_attachment_download_tools(settings, mcp)\n"

text = INIT.read_text(encoding="utf-8")

if IMPORT_LINE in text:
    sys.exit("already patched")
for anchor in (IMPORT_ANCHOR, CALL_ANCHOR):
    if text.count(anchor) != 1:
        sys.exit(f"anchor not found exactly once in {INIT}: {anchor!r}")

text = text.replace(IMPORT_ANCHOR, IMPORT_ANCHOR + IMPORT_LINE)
text = text.replace(CALL_ANCHOR, CALL_ANCHOR + CALL_LINE)
INIT.write_text(text, encoding="utf-8")
print("registered issue_download_attachment")
