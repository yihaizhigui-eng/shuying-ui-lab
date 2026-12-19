# -*- coding: utf-8 -*-
"""Shared errors for video copywriting recognition."""

from __future__ import annotations


class VideoCopywritingRecognitionFatalError(RuntimeError):
    """A recognition failure that should stop the whole task immediately."""
