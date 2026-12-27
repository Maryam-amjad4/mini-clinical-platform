"""Local web service for count questions. Listens on this computer only."""

import json
import os
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from clinical import query

PORT = 8000
WEB_APP = Path(__file__).resolve().parents[2] / "web" / "dist"


class CountRequest(BaseModel):
    # Unknown fields are refused, so nobody can slip in a patient ID or raw SQL.
    model_config = ConfigDict(extra="forbid")

    diagnosis: str | None = Field(None, max_length=40)
    drug: str | None = Field(None, max_length=200)
    min_age_at_first_drug: int | None = Field(None, ge=0, le=90)
    lab_code: str | None = Field(None, max_length=40)
    lab_comparison: Literal[">", ">=", "<", "<="] | None = None
    lab_value: float | None = None
    lab_timing: Literal["any", "later_day", "same_day_or_later"] = "any"
    gender: Literal["F", "M"] | None = None


def allowed_hosts() -> list[str]:
    """This computer, or the owner's own GitHub Codespace when running in one."""
    hosts = ["127.0.0.1", "localhost", "testserver"]
    name = os.getenv("CODESPACE_NAME")
    domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if name and domain:
        hosts.append(f"{name}-{PORT}.{domain}")
    return hosts


def read_report(out_dir: Path) -> dict:
    """Row totals and rule counts. These count rows, not patients."""
    with query.open_store(out_dir) as db:
        files = db.execute(
            "SELECT source_file, rows_in, rows_kept, rows_rejected FROM run_report ORDER BY rows_in"
        ).fetchall()
        rules = db.execute(
            """SELECT reason_code, source_file, action, count(*) FROM rejections
               GROUP BY ALL ORDER BY count(*) DESC, reason_code, source_file"""
        ).fetchall()
    bad_inputs = out_dir / "bad_inputs.json"
    return {
        "files": [
            {"file": f, "rows_in": i, "rows_kept": k, "rows_rejected": r}
            for f, i, k, r in files
        ],
        "rules": [
            {"reason": r, "file": f, "action": a, "rows": n} for r, f, a, n in rules
        ],
        "bad_inputs": json.loads(bad_inputs.read_text())
        if bad_inputs.is_file()
        else [],
    }


def create_app(out_dir: Path) -> FastAPI:
    app = FastAPI(title="Mini Clinical Data Platform")
    # Stops other websites from reaching this service through the visitor's browser.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts())

    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, error: RequestValidationError):
        # The default response repeats the submitted value, which could hold an identifier.
        known = CountRequest.model_fields
        fields = {str(e["loc"][-1]) for e in error.errors()} & set(known)
        detail = (
            f"Check: {', '.join(sorted(fields))}."
            if fields
            else "Unknown field or format."
        )
        return JSONResponse(
            {"detail": f"Request not accepted. {detail}"}, status_code=422
        )

    @app.exception_handler(query.QueryError)
    def invalid_question(_: Request, error: query.QueryError):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.get("/api/options")
    def options() -> dict:
        return query.list_options(out_dir)

    @app.get("/api/report")
    def report() -> dict:
        return read_report(out_dir)

    @app.post("/api/count")
    def count(request: CountRequest) -> query.Result:
        return query.count_patients(out_dir, query.Question(**request.model_dump()))

    if WEB_APP.is_dir():
        app.mount("/", StaticFiles(directory=WEB_APP, html=True))
    return app


def serve(out_dir: Path, port: int = PORT) -> None:
    query.open_store(Path(out_dir)).close()  # fail now, not on the first question
    print(f"Open http://127.0.0.1:{port}")
    uvicorn.run(
        create_app(Path(out_dir)), host="127.0.0.1", port=port, log_level="warning"
    )
