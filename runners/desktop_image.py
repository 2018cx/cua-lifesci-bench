"""Host-side image selection for the benchmark's custom desktop."""

import os
import re

DEFAULT_DESKTOP_IMAGE = "localhost:5000/lifesci-gui:1.4"
DESKTOP_IMAGE_ENV = "LIFESCI_DESKTOP_IMAGE"

# Conservative subset of OCI references: registry/repository, optional tag or
# sha256 digest. This is a reference, not a URL or a container runtime option.
_REFERENCE = re.compile(
    r"[a-z0-9][a-z0-9.-]*(?::[0-9]+)?/"
    r"[a-z0-9]+(?:[._-]+[a-z0-9]+)*(?:/[a-z0-9]+(?:[._-]+[a-z0-9]+)*)*"
    r"(?::[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127})?"
    r"(?:@sha256:[a-f0-9]{64})?",
    re.ASCII,
)


def desktop_image() -> str:
    """Resolve an operator-configured image when the host loads a task."""
    value = os.environ.get(DESKTOP_IMAGE_ENV, DEFAULT_DESKTOP_IMAGE)
    if not _REFERENCE.fullmatch(value):
        raise ValueError(
            f"{DESKTOP_IMAGE_ENV} must be a container image reference "
            "such as registry.example.org/team/lifesci-gui:1.4"
        )
    return value
