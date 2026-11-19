"""AI Engine (Backend 1). Публичный API для объединения с Backend 2."""
from .engine import AIEngineError, generate_ai_insights
from .schemas import (
    AIResponseSchema,
    AnalyzeResponse,
    BridgeProject,
    MarketPulse,
    ResumeBullet,
    RoadmapStep,
    SkillDemand,
)

__all__ = [
    "generate_ai_insights", "AIEngineError", "AIResponseSchema", "AnalyzeResponse",
    "MarketPulse", "SkillDemand", "RoadmapStep", "BridgeProject", "ResumeBullet",
]
