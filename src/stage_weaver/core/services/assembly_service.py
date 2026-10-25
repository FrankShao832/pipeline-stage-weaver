"""AssemblyService — the real assembly engine (P2).

Replaces MockAssemblyService. Flow (per development plan W2.3):
    1. pull the shot's manifest via reader (list_assets_by_shot)
    2. resolve each asset path (three-state: db → canonical → missing)
    3. create the shot stage (root /Shot/{shot}, rule #1)
    4. add_reference for every non-missing asset (rule #1: no declared type)
    5. apply optional variant selections
    6. save the shot stage to disk (shot_output_path)
    7. record pins (PinService) + history (HistoryService)

Missing assets are recorded and skipped — assembly still succeeds with an
empty stage, which is the P2 success-path demonstration when the mock
catalog has no real files on disk yet.
"""

from __future__ import annotations

from pathlib import Path

from stage_weaver.core.domain.assembly import (
    AssemblyResult,
    AssemblySpec,
    VariantChoice,
)
from stage_weaver.core.pipeline.paths import (
    resolve_asset_path,
    shot_output_path,
)
from stage_weaver.core.services.history_service import (
    AssemblyHistoryRecord,
    HistoryService,
)
from stage_weaver.core.services.pin_service import PinService
from stage_weaver.core.services.shot_query_service import ShotQueryService
from stage_weaver.core.usd.composition import add_reference, set_variant
from stage_weaver.core.usd.path_utils import SHOT_ROOT_PRIM, asset_prim_path, shot_prim_path
from stage_weaver.core.usd.stage_factory import (
    create_stage_atomic,
    publish_atomic,
)


class AssemblyService:
    """Real USD assembly engine (zero Qt, core-only)."""

    def __init__(
        self,
        reader,
        publish_root: Path | None = None,
    ) -> None:
        self.reader = reader
        self.publish_root = publish_root  # None → resolve_publish_root() default
        self.query = ShotQueryService(reader)
        self.pins = PinService()
        self.history = HistoryService()

    def assemble(
        self,
        spec: AssemblySpec,
        variants: list[VariantChoice] | None = None,
    ) -> AssemblyResult:
        """Assemble a shot stage from its manifest. Returns AssemblyResult."""
        result = AssemblyResult(spec=spec)

        # 1. Pull the manifest (ShotQueryService applies latest-version status).
        refs = self.query.list_assets(spec.show, spec.seq, spec.shot)
        result.refs = refs

        # 2. Resolve paths (db → canonical → missing) and split.
        resolved: list[tuple] = []  # (ref, resolved_path)
        for ref in refs:
            rp = resolve_asset_path(
                ref, spec.show, spec.seq, spec.shot, self.publish_root
            )
            if rp.source == "missing":
                result.missing.append(ref)
            else:
                resolved.append((ref, rp))

        # 3. Outdated detection comes from ShotQueryService's status field.
        result.outdated = [ref for ref in refs if ref.status == "outdated"]

        # 4. Build the shot stage (root /Shot/{shot}, rule #1).
        # Atomic publish: shot.usda is a derived artifact at a FIXED path,
        # overwritten on each assembly (decision 2026-09-08). Writing to a
        # unique temp sibling + os.replace avoids (a) half-written files and
        # (b) pxr's "layer already exists with identifier" when the same
        # process re-assembles a path whose layer is still cached (e.g. the
        # GUI preview holding the previous stage).
        out_path = shot_output_path(
            spec.show, spec.seq, spec.shot, self.publish_root
        )
        # defaultPrim anchors on the CONTAINER (/Shot), not on the shot prim:
        # USD requires defaultPrim to be a root-level name, and authoring it on
        # a nested prim yields "@file@<defaultPrim>"-hostile output. The shot
        # prim below is created typeless by add_reference(), so the stage shape
        # is unchanged (/Shot/<shot>/<asset>).
        stage, tmp_path = create_stage_atomic(
            out_path, root_prim=SHOT_ROOT_PRIM
        )
        # Define the (typeless) shot prim up front rather than letting the
        # first add_reference() create it: a shot whose refs are ALL missing
        # still publishes a stage where /Shot/<shot> resolves, so downstream
        # `@file@</Shot/<shot>` references keep working (rule #1: no type).
        stage.DefinePrim(str(shot_prim_path(spec.shot)))

        # 5. Add references + apply variants for every resolvable asset.
        for ref, rp in resolved:
            prim_path = str(asset_prim_path(spec.shot, ref.name))
            add_reference(stage, prim_path, rp.path)
            self.pins.pin(spec.show, spec.seq, spec.shot, ref)
        for v in variants or []:
            prim_path = str(asset_prim_path(spec.shot, v.asset_ref.name))
            set_variant(stage, prim_path, v.variant_set, v.variant_name)

        # 6. Save + atomically replace the fixed output path + record history.
        publish_atomic(stage, tmp_path, out_path)
        result.output_path = out_path
        result.success = True
        result.message = (
            f"assembled {len(resolved)}/{len(refs)} refs "
            f"({len(result.missing)} missing, {len(result.outdated)} outdated)"
        )
        self.history.add(
            AssemblyHistoryRecord(
                show=spec.show,
                seq=spec.seq,
                shot=spec.shot,
                status="success",
                refs_total=len(refs),
                refs_missing=len(result.missing),
                refs_outdated=len(result.outdated),
                output_path=str(out_path),
            )
        )
        return result
