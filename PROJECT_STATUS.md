# Project status

Prototype: local Streamlit app, not production-ready. The app and test suite were drafted with AI assistance and reviewed and tested locally.

Verified: 18 unittest cases passed with the current environment using `.\.venv\Scripts\python.exe -m unittest test_app -v`. Bare-mode Streamlit warnings appeared on import.

Manual smoke check: demo views opened; synthetic CSV and single-sheet XLSX imports produced 2,562 records. The multi-sheet export downloads, but reimport reads its first summary sheet, not the catalogue.

Next: add worksheet selection, verify a fresh isolated installation, expand edge-case and performance tests, and split the monolithic app into maintainable modules. Streamlit reports deprecated width arguments.