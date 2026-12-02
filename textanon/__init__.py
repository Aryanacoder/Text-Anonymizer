"""Text Anonymizer: find and mask names, addresses, phone numbers and other
identifying details in documents, page by page, with a human review.

    from textanon import pipeline
    pipeline.anonymize_file("report.pdf", "out/")          # masked PDF + Markdown + JSON
    pipeline.anonymize_text("Capt. John Smith, tel 03-1234-5678")
"""

__version__ = "1.0.0"
