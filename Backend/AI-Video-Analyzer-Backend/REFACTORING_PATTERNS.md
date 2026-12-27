# Refactored design patterns

This refactor applies three design patterns to the existing AI Video Analyzer workflow.

## Creational pattern: Factory

TranscriberFactory in AI-summarizer-main/AI-Video-Assistant--main/core/transcriber.py creates a transcription strategy from the selected language. English uses WhisperStrategy; Hindi or Hinglish uses SarvamStrategy.

## Behavioral pattern: Strategy

ITranscriptionStrategy defines the chunk transcription operation. The concrete strategies wrap the existing Whisper and Sarvam provider functions. transcribe_all() selects one strategy for the requested media and uses it for each chunk.

## Structural patterns: Facade and Adapter

VideoAssistantAdapter in backend/analysis_facade.py wraps the existing bridge and maps its snake_case result keys to the backend's stable camelCase contract. AnalyzerFacade exposes one analysis entry point to ai_service.py, hiding the bridge's integration details.

## Behavioral pattern: Observer

AnalysisEventPublisher notifies subscribed observers after an uploaded or URL-based analysis is saved. HistoryLogger subscribes and writes the activity entry to the existing database. The ingest routes publish events instead of directly writing history.

## Files changed

- AI-summarizer-main/AI-Video-Assistant--main/core/transcriber.py
- backend/analysis_facade.py (new)
- backend/analysis_events.py (new)
- backend/ai_service.py
- backend/routes/ingest.py

The existing JSON database and shared Chroma collection are unchanged; media-scoped vector retrieval remains a separate improvement.

