#!/usr/bin/env bash
cd "$(dirname "$0")"
python -m uvicorn app.main:app --reload --port ${PORT:-8000}
