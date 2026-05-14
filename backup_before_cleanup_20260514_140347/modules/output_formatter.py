from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class OutputMetadata:
    publish_id: str
    run_id: str
    platform: str
    status: str


@dataclass
class IdeaOutput:
    title: str
    pattern_id: str
    source: str
    trigger: str
    reach_score: int | float
    confidence_score: int | float


@dataclass
class CreativeDecision:
    hook: str
    open_loop_question: str
    loop_design: str
    visual_hook: str
    fusion_score: int | float
    decision: str


@dataclass
class MediaPlan:
    asset_type: str
    video_style: str
    duration_seconds: int | float
    video_prompt: str
    negative_prompt: str


@dataclass
class PlatformPlan:
    platform: str
    caption: str
    hashtags: list[str]


@dataclass
class ReviewState:
    human_approved: bool
    requires_human_approval: bool
    status: str


@dataclass
class PublishOutput:
    metadata: OutputMetadata
    idea: IdeaOutput
    creative_decision: CreativeDecision
    media_plan: MediaPlan
    platform_plan: PlatformPlan
    review_state: ReviewState

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def format_publish_output(publish_item: dict[str, Any]) -> dict[str, Any]:
    content = publish_item.get("content", {})
    idea = content.get("idea", {})
    fusion = content.get("fusion", {})

    output = PublishOutput(
        metadata=OutputMetadata(
            publish_id=publish_item.get("publish_id", ""),
            run_id=publish_item.get("run_id", ""),
            platform=publish_item.get("platform", ""),
            status=publish_item.get("status", ""),
        ),
        idea=IdeaOutput(
            title=idea.get("idea_title", ""),
            pattern_id=idea.get("pattern_id", ""),
            source=idea.get("source", ""),
            trigger=idea.get("primary_trigger", ""),
            reach_score=idea.get("reach_score", 0),
            confidence_score=idea.get("confidence_score", 0),
        ),
        creative_decision=CreativeDecision(
            hook=content.get("hook", ""),
            open_loop_question=fusion.get("open_loop_question", ""),
            loop_design=fusion.get("loop_design", ""),
            visual_hook=fusion.get("visual_hook", ""),
            fusion_score=fusion.get("fusion_score", 0),
            decision=fusion.get("decision", ""),
        ),
        media_plan=MediaPlan(
            asset_type=content.get("asset_type", ""),
            video_style=content.get("video_style", ""),
            duration_seconds=content.get("video_duration_seconds", 0),
            video_prompt=content.get("video_prompt", ""),
            negative_prompt=content.get("negative_prompt", ""),
        ),
        platform_plan=PlatformPlan(
            platform=publish_item.get("platform", ""),
            caption=publish_item.get("caption", ""),
            hashtags=publish_item.get("hashtags", []),
        ),
        review_state=ReviewState(
            human_approved=publish_item.get("human_approved", False),
            requires_human_approval=publish_item.get("requires_human_approval", True),
            status=publish_item.get("status", ""),
        ),
    )

    return output.to_dict()