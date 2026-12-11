"""Structured logging configuration for PlacementOps."""

import logging
import sys


def configure_logging(debug: bool = False) -> None:
    """Configure root application logger with consistent formatting."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
