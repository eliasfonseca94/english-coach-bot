"""
Tests for the pure logic in coach.py — no API key or network needed.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("GEMINI_API_KEY", "dummy-key")

import coach


def test_to_gemini_history_maps_roles_and_text():
    rows = [
        {"role": "user", "content": "Hola"},
        {"role": "model", "content": "Hi! 📝 Corrections: ..."},
    ]
    contents = coach.to_gemini_history(rows)
    assert len(contents) == 2
    assert contents[0].role == "user"
    assert contents[0].parts[0].text == "Hola"
    assert contents[1].role == "model"


def test_extract_text_handles_empty_response():
    class FakeResponse:
        text = None

    result = coach._extract_text(FakeResponse())
    assert "rephrasing" in result  # graceful fallback, not a crash


def test_extract_text_strips_whitespace():
    class FakeResponse:
        text = "  hello  \n"

    assert coach._extract_text(FakeResponse()) == "hello"
