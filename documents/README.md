# Building MediFind PDFs

Use `guidegen.py` for every PDF in this folder. The editable JSON files are the source for the generated PDFs, so make changes in JSON and regenerate the matching PDF.

## Install the PDF library

Run this once in PowerShell:

```powershell
python -m pip install reportlab
```

## Build a line-by-line code guide

For a new source file, create a blank guide JSON first:

```powershell
python documents/guidegen.py skeleton backend/src/main/java/com/medifind/Example.java -o documents/backend/guide-data/Example.java.guide.json
```

Write a specific explanation for every non-blank source line. Explain what the line does with MediFind's actual request, customer, database row, or setting. Then check that no source lines were missed and build the PDF:

```powershell
python documents/guidegen.py check backend/src/main/java/com/medifind/Example.java documents/backend/guide-data/Example.java.guide.json
python documents/guidegen.py build backend/src/main/java/com/medifind/Example.java documents/backend/guide-data/Example.java.guide.json -o documents/backend/Example.java.pdf
```

Never include actual `.env` values, passwords, tokens, or connection strings. Use a redacted example instead.

## Build a narrative guide

Narrative guides use a JSON file with `title`, `subtitle`, `overview`, and `sections`. Each section has a `heading` and lists of `paragraphs` or `bullets`:

```powershell
python documents/guidegen.py document documents/guide-data/example.guide.json -o documents/example.pdf
```

## Architecture references

The team's architecture and original project reference PDFs are kept as project references. Update them only when the team requests an architecture change.
