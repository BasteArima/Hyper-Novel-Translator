"""Document import: parse books (TXT/DOCX/...) into chapters and segments.

Stage 1 covers TXT/Markdown and DOCX. EPUB/FB2/PDF/RTF/HTML and OCR arrive in
Stage 5; new formats just add a parser that returns a ``ParsedBook``.
"""
