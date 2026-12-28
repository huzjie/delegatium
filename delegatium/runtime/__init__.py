"""运行时：把 chain / policy / authorize / audit 串成一条可审计的管线。"""

from .pipeline import (
    DelegationPipeline,
    build_pipeline,
    PipelineResult,
)
from .simulate import (
    SCENARIOS,
    run_simulation,
)

__all__ = [
    "DelegationPipeline", "build_pipeline", "PipelineResult",
    "SCENARIOS", "run_simulation",
]
