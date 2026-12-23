"""Resource-limited text extraction subprocess. No embedded scripts or attachments."""

import io
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (12, 12))

from pypdf import PdfReader

pdf = PdfReader(io.BytesIO(sys.stdin.buffer.read(10_000_001)))
if pdf.is_encrypted or len(pdf.pages) > 200:
    sys.exit(1)
size = 0
for n, page in enumerate(pdf.pages):
    text = page.extract_text()
    if text.strip():
        size += len(text)
        if size > 300000:
            sys.exit(1)
        print(f"\n[Page {n + 1}]\n{text}")
