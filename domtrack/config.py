from __future__ import annotations

from dataclasses import dataclass, field


DEFAULT_DYNAMIC_CLASSES: tuple[str, ...] = (
    "d-none", "d-tablecell", "d-block", "active", "addctived",
    "show", "hidden", "fade", "collapse", "collapsing", "open", "closed",
)


@dataclass
class TracerConfig:
    url: str
    target_selector: str | None = None
    viewport: dict[str, int] = field(
        default_factory=lambda: {"width": 1440, "height": 900}
    )
    headless: bool = False
    browser_cdp_url: str | None = None
    goto_timeout_ms: int = 360_000
    wait_until: str = "domcontentloaded"

    # Mutation capture limits
    max_text: int = 500
    max_nodes: int = 50

    # Full-snapshot limits (rrweb-style serialized DOM tree)
    snapshot_max_depth: int = 20
    snapshot_max_nodes: int = 20000
    dynamic_classes: tuple[str, ...] = DEFAULT_DYNAMIC_CLASSES

    # Event capture — mousemove intentionally excluded
    capture_events: bool = True
    scroll_throttle_ms: int = 100

    # Recording mode
    duration_ms: int | None = None
    settle_ms: int = 0

    output_dir: str = ".files"

    def __post_init__(self) -> None:
        if not self.url:
            raise ValueError("url is required")
        if self.duration_ms is not None and self.duration_ms < 0:
            raise ValueError("duration_ms must be >= 0")
