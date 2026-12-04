"""Cho phép chạy ``python -m stroke_advisor <lệnh>`` (tương đương lệnh ``stroke-advisor``)."""

from .cli import main

raise SystemExit(main())
