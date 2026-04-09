"""Built-in signal classifiers for the Synapse monitor."""
from __future__ import annotations

from .forgetting import ForgettingClassifier
from .hallucination import HallucinationClassifier
from .jailbreaking import JailbreakingClassifier
from .laziness import LazinessClassifier
from .nsfw import NSFWClassifier
from .task_failure import TaskFailureClassifier
from .user_frustration import UserFrustrationClassifier
from .wins import WinsClassifier


def get_all_classifiers() -> list:
    """Return instances of all built-in classifiers."""
    return [
        TaskFailureClassifier(),
        UserFrustrationClassifier(),
        ForgettingClassifier(),
        LazinessClassifier(),
        NSFWClassifier(),
        JailbreakingClassifier(),
        HallucinationClassifier(),
        WinsClassifier(),
    ]


__all__ = [
    "TaskFailureClassifier",
    "UserFrustrationClassifier",
    "ForgettingClassifier",
    "LazinessClassifier",
    "NSFWClassifier",
    "JailbreakingClassifier",
    "HallucinationClassifier",
    "WinsClassifier",
    "get_all_classifiers",
]
