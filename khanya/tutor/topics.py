"""Which topic each challenge tests, and which lesson to go back to when it goes badly."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    id: str
    track: str
    label: str
    lesson_id: str
    challenges: tuple[str, ...]


TOPICS: tuple[Topic, ...] = (
    Topic("py-functions", "python", "Functions and comparisons", "python-1", ("py-1", "py-9", "py-10")),
    Topic("py-collections", "python", "Lists and dictionaries", "python-2", ("py-2", "py-3", "py-5", "py-6", "py-11")),
    Topic("py-algorithms", "python", "Problem solving", "python-4", ("py-4", "py-7", "py-8")),
    Topic("ds-pandas", "datascience", "Working with tables", "ds-2", ("dc-1", "dc-3", "dc-8")),
    Topic("ds-cleaning", "datascience", "Cleaning data", "ds-3", ("dc-2", "dc-4")),
    Topic("ds-statistics", "datascience", "Statistics", "ds-6", ("dc-6", "dm-1")),
    Topic("ds-modelling", "datascience", "Training a model", "ds-8", ("dc-5", "dm-2")),
    Topic("ds-evaluation", "datascience", "Judging a model", "ds-9", ("dc-7", "dm-3")),
    Topic("java-objects", "java", "Classes and objects", "java-1", ("jv-1", "jv-4", "jv-7", "jv-8")),
    Topic("java-collections", "java", "Collections and streams", "java-2", ("jv-3", "jv-6")),
    Topic("java-errors", "java", "Exceptions and files", "java-3", ("jv-2", "jv-5")),
    Topic("spring-web", "spring", "REST endpoints", "spring-2", ("sp-2", "sp-5")),
    Topic("spring-layers", "spring", "Layers and injection", "spring-3", ("sp-1", "sp-4", "sp-6")),
    Topic("spring-data", "spring", "Saving data", "spring-4", ("sp-3",)),
    Topic("spring-errors", "spring", "Validation and errors", "spring-5", ("sp-7", "sp-8")),
    Topic("spring-security", "spring", "Securing an API", "spring-6", ("sp-9",)),
)

_BY_CHALLENGE = {cid: topic for topic in TOPICS for cid in topic.challenges}


def topic_of(challenge_id: str) -> Topic:
    return _BY_CHALLENGE[challenge_id]
