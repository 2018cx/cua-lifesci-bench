"""Resolve the host's strict desktop image reference at task-load time."""

import os
import re

DESKTOP_IMAGE_ENV = "LIFESCI_DESKTOP_IMAGE"
DEFAULT_DESKTOP_IMAGE = "localhost:5000/lifesci-gui:1.6"

# Registry-qualified tagged or SHA-256-pinned references only; no Docker flags
# or URLs, and do not silently default a mistyped override to an implicit tag.
_HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
_TAG = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}"
_DIGEST = r"sha256:[a-f0-9]{64}"
_REFERENCE = re.compile(
    rf"{_HOST_LABEL}(?:\.{_HOST_LABEL})*(?::[0-9]+)?/"
    rf"{_COMPONENT}(?:/{_COMPONENT})*"
    rf"(?::{_TAG}(?:@{_DIGEST})?|@{_DIGEST})",
    re.ASCII,
)


def desktop_image() -> str:
    """Use the release default unless the runner explicitly sets an image."""
    value = os.environ.get(DESKTOP_IMAGE_ENV, DEFAULT_DESKTOP_IMAGE)
    if _REFERENCE.fullmatch(value) is None:
        raise ValueError(
            f"{DESKTOP_IMAGE_ENV} must be a registry-qualified image with a tag "
            "or SHA-256 digest, such as registry.example.org/team/lifesci-gui:1.6"
        )
    return value
