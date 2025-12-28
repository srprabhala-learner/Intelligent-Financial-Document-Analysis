"""Main entry point for Streamlit application."""

import sys
from pathlib import Path

# Add src to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path.parent))

from src.ui.streamlit_app import main

if __name__ == "__main__":
    main()

