"""Facade and adapter boundary around the integrated video assistant pipeline."""
from typing import Any, Dict, Optional

import video_assistant_bridge


class VideoAssistantAdapter:
    """Translate the legacy bridge contract to the backend analysis contract."""

    def __init__(self, bridge: Any = None) -> None:
        self._bridge = bridge or video_assistant_bridge

    def analyze(self, source: str, language: str = "english") -> Dict[str, Any]:
        legacy_result = self._bridge.run_pipeline_safe(source, language=language)
        return {
            "title": legacy_result.get("title", ""),
            "transcript": legacy_result.get("transcript", ""),
            "summary": legacy_result.get("summary", ""),
            "actionItems": legacy_result.get("action_items", ""),
            "keyDecisions": legacy_result.get("key_decisions", ""),
            "openQuestions": legacy_result.get("open_questions", ""),
            "engine": legacy_result.get("engine", ""),
            "chunksCount": legacy_result.get("chunks_count", 0),
        }


class AnalyzerFacade:
    """Expose one stable analysis entry point and hide bridge details."""

    def __init__(self, adapter: Optional[VideoAssistantAdapter] = None) -> None:
        self._adapter = adapter or VideoAssistantAdapter()

    def analyze(self, source: str, language: str = "english") -> Dict[str, Any]:
        return self._adapter.analyze(source, language=language)

