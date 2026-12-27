"""Observer-based notifications for completed media analysis."""
from dataclasses import dataclass
from typing import List, Protocol

import database


@dataclass(frozen=True)
class AnalysisCompleted:
    """A successfully stored media analysis that should be added to activity history."""

    activity_type: str
    title: str
    color: str
    media_id: str


class AnalysisObserver(Protocol):
    def on_analysis_completed(self, event: AnalysisCompleted) -> None:
        """Handle one completed analysis event."""


class HistoryLogger:
    """Observer that adapts analysis events to the existing history store."""

    def on_analysis_completed(self, event: AnalysisCompleted) -> None:
        database.add_history_entry({
            "type": event.activity_type,
            "title": event.title,
            "timestamp": "Just now",
            "color": event.color,
            "mediaId": event.media_id,
        })


class AnalysisEventPublisher:
    """Subject that notifies observers after an analysis is persisted."""

    def __init__(self) -> None:
        self._observers: List[AnalysisObserver] = []

    def subscribe(self, observer: AnalysisObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: AnalysisObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def publish(self, event: AnalysisCompleted) -> None:
        for observer in tuple(self._observers):
            observer.on_analysis_completed(event)


analysis_event_publisher = AnalysisEventPublisher()
analysis_event_publisher.subscribe(HistoryLogger())

