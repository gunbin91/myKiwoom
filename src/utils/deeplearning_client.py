# -*- coding: utf-8 -*-
"""
kiwoomDeepLearning 원격 분석 서버 HTTP 클라이언트
"""

from __future__ import annotations

from typing import Any, Dict, Optional
import requests

from .deeplearning_server_config import load_deeplearning_server_config


class DeepLearningClient:
    def __init__(self, base_url: Optional[str] = None, timeout_seconds: int = 60):
        self.timeout_seconds = timeout_seconds
        if base_url:
            self.base_url = base_url.rstrip("/")
        else:
            cfg = load_deeplearning_server_config()
            self.base_url = cfg.base_url.rstrip("/")

    @staticmethod
    def _format_http_error(url: str, response: requests.Response) -> str:
        """HTTP 오류 시 서버 응답 body의 message/error_details를 포함해 로그용 문자열 생성"""
        status = getattr(response, "status_code", "?")
        reason = getattr(response, "reason", "") or ""
        detail = ""
        try:
            body = response.json()
            if isinstance(body, dict):
                msg = body.get("message") or ""
                err = body.get("error_details")
                if msg and err is not None:
                    detail = f"{msg} | error_details={err}"
                elif msg:
                    detail = str(msg)
                elif err is not None:
                    detail = f"error_details={err}"
                else:
                    detail = str(body)[:1000]
            else:
                detail = str(body)[:1000]
        except Exception:
            try:
                detail = (response.text or "")[:1000]
            except Exception:
                detail = ""

        base = f"{status} Server Error: {reason} for url: {url}".strip()
        return f"{base} | {detail}" if detail else base

    def health(self) -> Dict[str, Any]:
        url = f"{self.base_url}/health"
        r = requests.get(url, timeout=(5, 10))
        if not r.ok:
            raise requests.HTTPError(self._format_http_error(url, r), response=r)
        return r.json()

    def run_analysis(self, analysis_date: Optional[str] = None) -> Dict[str, Any]:
        """
        실시간 분석 실행 (요청 시점에 분석 수행)
        - analysis_date 미지정 시 서버가 '오늘' 기준으로 실행
        """
        url = f"{self.base_url}/v1/analysis/run"
        payload: Dict[str, Any] = {}
        if analysis_date:
            payload["analysis_date"] = analysis_date

        # 분석 로직은 시간이 오래 걸릴 수 있으므로 read timeout을 크게 둔다.
        # connect timeout은 짧게 유지.
        r = requests.post(url, json=payload, timeout=(5, int(self.timeout_seconds)))
        if not r.ok:
            # 서버가 준 상세 원인(날짜 불일치 등)을 예외 메시지에 포함 → 상위 로그에 남김
            raise requests.HTTPError(self._format_http_error(url, r), response=r)
        return r.json()


