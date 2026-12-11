"""FastAPI web server and REST API for LaunchLens."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

from launchlens import ATTRIBUTION, __version__
from launchlens.analytics_engine import (
    SOL_PRICE_MAX,
    SOL_PRICE_MIN,
    build_editorial_brief,
    build_study_csv,
    compute_study,
    compute_treasury_stress,
)
from launchlens.card_renderer import (
    VALID_CARD_IDS,
    render_embed_html,
    render_social_card_png,
)
from launchlens.data_collector import (
    default_snapshot_path,
    load_snapshot,
    resolve_api_tier,
)

ALLOWED_EVIDENCE_SUFFIXES: frozenset[str] = frozenset({".png", ".json", ".csv"})
MEDIA_TYPES_BY_SUFFIX: dict[str, str] = {
    ".png": "image/png",
    ".json": "application/json",
    ".csv": "text/csv; charset=utf-8",
}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _resolve_safe_file(base_dir: Path, relative_name: str) -> Path:
    """Strictly validate a filename stays inside base_dir using is_relative_to."""
    if (
        not relative_name
        or "\x00" in relative_name
        or "/" in relative_name
        or "\\" in relative_name
        or ".." in relative_name
        or relative_name.startswith(".")
    ):
        raise HTTPException(status_code=400, detail="Invalid filename")

    base_resolved = base_dir.resolve()
    candidate = (base_resolved / relative_name).resolve()
    if not candidate.is_relative_to(base_resolved) or candidate == base_resolved:
        raise HTTPException(status_code=400, detail="Path traversal rejected")
    return candidate


def create_app(
    *,
    snapshot_path: Path | None = None,
    web_dir: Path | None = None,
    evidence_dir: Path | None = None,
) -> FastAPI:
    """Construct the LaunchLens FastAPI application."""
    root = _repo_root()
    snap_file = Path(snapshot_path) if snapshot_path is not None else default_snapshot_path()
    web_root = Path(web_dir) if web_dir is not None else (root / "web")
    ev_root = Path(evidence_dir) if evidence_dir is not None else (root / "docs" / "evidence")

    app = FastAPI(
        title="LaunchLens",
        version=__version__,
        description=(
            "Solana Launchpad Liquidity Survival Study, Public SOL Treasury Risk Engine, "
            "and Embeddable Writer Chart Studio powered by CoinGecko and GeckoTerminal."
        ),
    )

    state: dict[str, Any] = {
        "mtime": None,
        "snapshot": None,
        "study": None,
    }

    def _get_snapshot_and_study() -> tuple[dict[str, Any], dict[str, Any]]:
        if not snap_file.exists():
            raise HTTPException(
                status_code=503,
                detail=(
                    f"Live study snapshot not found at {snap_file.name}. "
                    "Run benchmarks/capture_solana_analytics_study.py first."
                ),
            )
        mtime = snap_file.stat().st_mtime
        if state["snapshot"] is None or state["mtime"] != mtime:
            snap = load_snapshot(snap_file)
            study = compute_study(snap)
            state["mtime"] = mtime
            state["snapshot"] = snap
            state["study"] = study
        return state["snapshot"], state["study"]

    def _serve_web_asset(filename: str, media_type: str) -> FileResponse:
        target = _resolve_safe_file(web_root, filename)
        if not target.is_file():
            raise HTTPException(status_code=404, detail=f"Web asset {filename} not found")
        return FileResponse(target, media_type=media_type)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return _serve_web_asset("index.html", "text/html; charset=utf-8")

    @app.get("/styles.css", include_in_schema=False)
    def styles_css() -> FileResponse:
        return _serve_web_asset("styles.css", "text/css; charset=utf-8")

    @app.get("/app.js", include_in_schema=False)
    def app_js() -> FileResponse:
        return _serve_web_asset("app.js", "application/javascript; charset=utf-8")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        tier_info, _ = resolve_api_tier()
        _, study = _get_snapshot_and_study()
        hm = study["headline_metrics"]
        t_sum = study["treasury_summary"]["summary"]
        return {
            "status": "ok",
            "service": "LaunchLens",
            "version": __version__,
            "api_tier": tier_info.model_dump(),
            "solana_slot": study["solana_slot"],
            "total_pools_studied": hm["total_pools"],
            "launchpad_count": hm["launchpad_count"],
            "treasury_companies_count": t_sum["total_companies"],
            "attribution": dict(ATTRIBUTION),
        }

    @app.get("/api/study")
    def get_study() -> dict[str, Any]:
        _, study = _get_snapshot_and_study()
        return study

    @app.get("/api/treasury")
    def get_treasury(
        sol_price_override: float | None = Query(
            default=None,
            ge=SOL_PRICE_MIN,
            le=SOL_PRICE_MAX,
            description="Optional SOL/USD stress-test price between $10 and $500",
        ),
    ) -> dict[str, Any]:
        snapshot, _ = _get_snapshot_and_study()
        return compute_treasury_stress(snapshot, sol_price_override=sol_price_override)

    @app.get("/api/brief")
    def get_brief(
        request: Request,
        sol_price_override: float | None = Query(
            default=None,
            ge=SOL_PRICE_MIN,
            le=SOL_PRICE_MAX,
            description="Optional SOL/USD stress-test price between $10 and $500",
        ),
    ) -> dict[str, Any]:
        snapshot, study = _get_snapshot_and_study()
        treasury = (
            study["treasury_summary"]
            if sol_price_override is None
            else compute_treasury_stress(snapshot, sol_price_override=sol_price_override)
        )
        base_url = str(request.base_url).rstrip("/")
        return build_editorial_brief(
            study,
            treasury,
            base_url=base_url,
            sol_price_override=sol_price_override,
        )

    @app.get("/embed/{card_id}", response_class=HTMLResponse)
    def get_embed(
        card_id: str,
        sol_price_override: float | None = Query(
            default=None,
            ge=SOL_PRICE_MIN,
            le=SOL_PRICE_MAX,
        ),
        theme: Literal["light", "dark"] = Query(default="light"),
    ) -> HTMLResponse:
        if card_id not in VALID_CARD_IDS:
            raise HTTPException(status_code=404, detail=f"Unknown embed card: {card_id}")
        snapshot, study = _get_snapshot_and_study()
        treasury = (
            study["treasury_summary"]
            if sol_price_override is None
            else compute_treasury_stress(snapshot, sol_price_override=sol_price_override)
        )
        html_doc = render_embed_html(card_id, study, treasury, theme=theme)
        return HTMLResponse(
            content=html_doc,
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/api/cards/{card_id}.png")
    def get_social_card_png(
        card_id: str,
        sol_price_override: float | None = Query(
            default=None,
            ge=SOL_PRICE_MIN,
            le=SOL_PRICE_MAX,
        ),
    ) -> Response:
        if card_id not in VALID_CARD_IDS:
            raise HTTPException(status_code=404, detail=f"Unknown card: {card_id}")
        snapshot, study = _get_snapshot_and_study()
        treasury = (
            study["treasury_summary"]
            if sol_price_override is None
            else compute_treasury_stress(snapshot, sol_price_override=sol_price_override)
        )
        png_bytes = render_social_card_png(card_id, study, treasury)
        return Response(
            content=png_bytes,
            media_type="image/png",
            headers={
                "Content-Disposition": f'inline; filename="launchlens-{card_id}.png"',
                "Cache-Control": "public, max-age=60",
            },
        )

    @app.get("/api/export/csv")
    def export_csv() -> Response:
        _, study = _get_snapshot_and_study()
        csv_text = build_study_csv(study, study["treasury_summary"])
        return Response(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="launchlens-solana-study.csv"'
            },
        )

    @app.get("/api/evidence/{filename:path}")
    def get_evidence(filename: str) -> FileResponse:
        target = _resolve_safe_file(ev_root, filename)
        suffix = target.suffix.lower()
        if suffix not in ALLOWED_EVIDENCE_SUFFIXES:
            raise HTTPException(status_code=400, detail="Unsupported evidence file type")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Evidence file not found")
        return FileResponse(target, media_type=MEDIA_TYPES_BY_SUFFIX[suffix])

    return app


app = create_app()


def main() -> None:
    """CLI entrypoint (`launchlens-server`) starting the editorial studio on port 8089."""
    host = os.environ.get("LAUNCHLENS_HOST", "127.0.0.1")
    port = int(os.environ.get("LAUNCHLENS_PORT", "8089"))
    uvicorn.run("launchlens.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
