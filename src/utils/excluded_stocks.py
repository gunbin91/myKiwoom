# -*- coding: utf-8 -*-
"""
사용자 지정 매수 제외 종목 관리
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

_PROJECT_ROOT = Path(__file__).parent.parent.parent
_LOCK = threading.RLock()
_CODE_RE = re.compile(r'^[0-9A-Z]{6}$')


def normalize_stock_code(value) -> str:
    """
    종목코드를 A 프리픽스 없는 6자리로 정규화. 형식이 올바르지 않으면 빈 문자열 반환.
    - 'A005930' → '005930'
    - '5930' → '005930'
    - '00088k' → '00088K'
    """
    s = str(value if value is not None else '').strip().upper()
    if len(s) == 7 and s.startswith('A'):
        s = s[1:]
    if s.isdigit() and 0 < len(s) < 6:
        s = s.zfill(6)
    return s if _CODE_RE.match(s) else ''


def _file_path(server_type: str) -> Path:
    server_type = 'real' if server_type == 'real' else 'mock'
    return _PROJECT_ROOT / 'data' / f'excluded_stocks_{server_type}.json'


def load_excluded_stocks(server_type: str) -> list:
    """제외 종목 목록 조회. 파일이 없으면 빈 목록, 손상되었으면 예외."""
    path = _file_path(server_type)
    with _LOCK:
        if not path.exists():
            return []
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            items = data.get('stocks') if isinstance(data, dict) else None
            if not isinstance(items, list):
                raise ValueError('stocks 목록이 없습니다.')
            result = []
            for item in items:
                code = normalize_stock_code(item.get('stock_code') if isinstance(item, dict) else None)
                if not code:
                    raise ValueError(f'잘못된 종목코드: {item}')
                result.append({
                    'stock_code': code,
                    'stock_name': str(item.get('stock_name') or '').strip(),
                    'added_at': str(item.get('added_at') or ''),
                })
            return result
        except Exception as e:
            raise RuntimeError(f'매수 제외 종목 파일을 읽을 수 없습니다 ({path.name}): {e}') from e


def get_excluded_stock_codes(server_type: str) -> list:
    return [item['stock_code'] for item in load_excluded_stocks(server_type)]


def _save(server_type: str, items: list) -> None:
    path = _file_path(server_type)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix('.json.tmp')
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump({'stocks': items}, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def add_excluded_stock(server_type: str, stock_code, stock_name='') -> tuple:
    """제외 종목 추가. (추가된 항목, 전체 목록) 반환."""
    code = normalize_stock_code(stock_code)
    if not code:
        raise ValueError('종목코드 형식이 올바르지 않습니다. (예: 005930)')
    name = str(stock_name or '').strip()[:40]
    with _LOCK:
        items = load_excluded_stocks(server_type)
        if any(item['stock_code'] == code for item in items):
            raise ValueError(f'이미 제외 종목에 등록되어 있습니다: {code}')
        item = {
            'stock_code': code,
            'stock_name': name,
            'added_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }
        items.insert(0, item)
        _save(server_type, items)
        return item, items


def remove_excluded_stock(server_type: str, stock_code) -> list:
    """제외 종목 삭제. 남은 목록 반환."""
    code = normalize_stock_code(stock_code)
    if not code:
        raise ValueError('종목코드 형식이 올바르지 않습니다.')
    with _LOCK:
        items = load_excluded_stocks(server_type)
        remaining = [item for item in items if item['stock_code'] != code]
        if len(remaining) == len(items):
            raise ValueError(f'제외 종목에 없는 종목입니다: {code}')
        _save(server_type, remaining)
        return remaining


def find_stock_name_locally(server_type: str, code: str) -> str:
    """최근 실행 상세 스냅샷과 체결 이력에서 종목명 검색."""
    server_type = 'real' if server_type == 'real' else 'mock'

    detail_dir = _PROJECT_ROOT / 'logs' / server_type / 'execution_details'
    if detail_dir.exists():
        files = sorted(detail_dir.glob('execution_detail_*.json'), reverse=True)[:30]
        for path in files:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for key in ('analysis_top60', 'excluded_candidates', 'buy_candidates', 'sell_candidates'):
                    for row in data.get(key) or []:
                        if isinstance(row, dict) and row.get('종목명') and normalize_stock_code(row.get('종목코드')) == code:
                            return str(row['종목명']).strip()
                for key in ('buy_results', 'sell_results'):
                    for row in (data.get(key) or {}).get('details') or []:
                        if isinstance(row, dict) and row.get('stock_name') and normalize_stock_code(row.get('stock_code')) == code:
                            return str(row['stock_name']).strip()
            except Exception:
                continue

    history_path = _PROJECT_ROOT / 'data' / 'order_history' / server_type / 'order_history.json'
    try:
        if history_path.exists():
            with open(history_path, 'r', encoding='utf-8') as f:
                orders = json.load(f).get('orders') or []
            for row in reversed(orders):
                if isinstance(row, dict) and row.get('stock_name') and normalize_stock_code(row.get('stock_code')) == code:
                    return str(row['stock_name']).strip()
    except Exception:
        pass
    return ''
