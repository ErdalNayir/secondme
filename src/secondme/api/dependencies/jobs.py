"""Shared request helpers for the jobs endpoints."""

from fastapi import Request


def job_service(request: Request):
    return request.app.state.container.jobs
