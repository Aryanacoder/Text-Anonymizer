"""MCP server (stdio): lets Claude Code, Claude Desktop, Cursor or any MCP client mask
documents and text before reading them.

    claude mcp add textanon -- textanon mcp
    (or in an MCP config:  {"command": "textanon", "args": ["mcp"], "env": {...}})

Tools
  anonymize_text(text)                          -> masked text + what was hidden (labels only)
  anonymize_file(path, output_dir, formats)     -> masked Markdown (+ files written to disk)
  supported_formats()                           -> file types it can read

The masking runs where this server runs, with the model you configure (TEXTANON_LLM_*), so
the agent only ever sees the masked text, never the original.
"""

from __future__ import annotations

from pathlib import Path

try:                                    # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:                     # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from . import doc, llm, pipeline

mcp = _Server("text-anonymizer", instructions="Mask identifying details in documents and text before reading them. Use anonymize_file for files on this machine and anonymize_text for text.")


@mcp.tool()
def anonymize_text(text: str, use_llm: bool = True) -> dict:
    """Mask names of people, companies (and what the server's profile adds), addresses, phone/fax numbers,
    e-mail addresses and ages in `text` (Japanese or English). Each distinct name becomes a
    stable label such as [PERSON 1] or [COMPANY 2]. Returns {masked, entities, stats};
    entities list labels and types only, never the original names."""
    return pipeline.anonymize_text(text, use_llm)


@mcp.tool()
def anonymize_file(path: str, output_dir: str = "", formats: list[str] | None = None,
                   use_llm: bool = True) -> dict:
    """Mask a document on this machine (PDF, image, Word, Excel, PowerPoint, .msg/.eml e-mail,
    text). Returns the masked, LLM-ready Markdown. If `output_dir` is given, the masked
    files are also written there (formats: any of "pdf", "md", "json"; default pdf + md).
    The file name is masked too."""
    src = Path(path).expanduser()
    if not src.is_file():
        raise ValueError(f"no such file: {src}")
    fmts = tuple(formats or ("pdf", "md"))
    r = pipeline.anonymize_file(src, output_dir or None, fmts, use_llm)
    return {"masked_name": r["masked_name"], "pages": r["pages"], "stats": r["stats"],
            "still_readable": r["leaks"], "markdown": r["markdown"], "files": r["files"]}


@mcp.tool()
def supported_formats() -> dict:
    """File types this server can mask, and the model it uses to find names."""
    return {"extensions": sorted(doc.SUPPORTED), "outputs": list(pipeline.FORMATS),
            "llm": llm.describe()}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
