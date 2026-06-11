#!/bin/sh
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"
gunicorn -c gunicorn/dev.py