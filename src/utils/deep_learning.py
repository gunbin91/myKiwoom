# -*- coding: utf-8 -*-
"""
kiwoomDeepLearning 모듈 연동 유틸리티
"""
import sys
import os
import io
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import joblib

# 환경 변수 설정
os.environ['PYTHONIOENCODING'] = 'utf-8'

# 원격 분석 서버 사용 시(기본), 로컬 kiwoomDeepLearning import/경로/모델 체크 로그는 노이즈가 되므로 비활성화
USE_LOCAL_KIWOOM_DEEPLEARNING = os.environ.get("MYKIWOOM_USE_LOCAL_KIWOOM_DEEPLEARNING", "0") == "1"

# kiwoomDeepLearning 프로젝트 경로 설정
# 프로젝트 루트에서 kiwoomDeepLearning 찾기 (동일 레벨 디렉토리)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
DEEP_LEARNING_PATH = os.path.join(PROJECT_ROOT, 'kiwoomDeepLearning')
DEEP_LEARNING_PATH = os.path.abspath(DEEP_LEARNING_PATH)

# Windows에서 posix 모듈 문제 해결을 위한 환경 변수 설정
if os.name == 'nt':  # Windows
    os.environ['PYTHONPATH'] = os.environ.get('PYTHONPATH', '') + os.pathsep + DEEP_LEARNING_PATH

if USE_LOCAL_KIWOOM_DEEPLEARNING:
    print(f"프로젝트 루트: {PROJECT_ROOT}")
    print(f"kiwoomDeepLearning 경로: {DEEP_LEARNING_PATH}")

    if os.path.exists(DEEP_LEARNING_PATH):
        sys.path.append(DEEP_LEARNING_PATH)
        print(f"✅ kiwoomDeepLearning 경로 추가됨: {DEEP_LEARNING_PATH}")

        # kiwoomDeepLearning의 가상환경 site-packages 경로 추가 (로컬 사용 시에만)
        venv_site_packages = os.path.join(DEEP_LEARNING_PATH, 'venv', 'lib', 'python3.12', 'site-packages')
        if os.path.exists(venv_site_packages):
            sys.path.insert(0, venv_site_packages)
            print(f"✅ kiwoomDeepLearning 가상환경 경로 추가됨: {venv_site_packages}")
        else:
            print(f"⚠️ kiwoomDeepLearning 가상환경 경로를 찾을 수 없습니다: {venv_site_packages}")
    else:
        print(f"❌ kiwoomDeepLearning 경로를 찾을 수 없습니다: {DEEP_LEARNING_PATH}")

try:
    if USE_LOCAL_KIWOOM_DEEPLEARNING:
        # kiwoomDeepLearning 모듈들 임포트 (로컬 분석 시에만)
        from ensemble import calculate_final_score
        from ml_model import predict_with_ml_model
        from data_fetcher import fetch_stock_list
        from scoring import calculate_factor_scores
        from smart_cache import get_cache
        from logger import log_info, log_warning, log_error
        print("✅ kiwoomDeepLearning 모듈 import 성공")
    else:
        # 원격 분석 사용 시: 더미로 두고 불필요한 ImportError/print 노이즈 방지
        raise ImportError("local kiwoomDeepLearning import disabled (remote mode)")
except ImportError as e:
    if USE_LOCAL_KIWOOM_DEEPLEARNING:
        print(f"Warning: kiwoomDeepLearning 모듈을 불러올 수 없습니다: {e}")
        print(f"경로 확인: {DEEP_LEARNING_PATH}")
        print(f"현재 sys.path: {sys.path[:3]}...")  # 처음 3개만 출력
    
    # 더미 함수들 정의 (개발 중 오류 방지)
    def calculate_final_score(df):
        return df
    
    def predict_with_ml_model(df):
        return df
    
    def fetch_stock_list():
        print("⚠️ 더미 fetch_stock_list 함수 사용 중 - 빈 DataFrame 반환")
        return pd.DataFrame()
    
    def calculate_factor_scores(df):
        return df
    
    def get_cache():
        return None
    
    def log_info(msg):
        print(f"INFO: {msg}")
    
    def log_warning(msg):
        print(f"WARNING: {msg}")
    
    def log_error(msg):
        print(f"ERROR: {msg}")


class DeepLearningAnalyzer:
    """kiwoomDeepLearning을 활용한 종목 분석 클래스"""
    
    def __init__(self):
        # 원격 분석 서버 사용 (WSL/별도 프로세스)
        # - 로컬 kiwoomDeepLearning 디렉토리 구조 변경/모델 변경에 덜 민감하게 만들기 위함
        self.use_remote_server = True
        self.model_path = os.path.join(DEEP_LEARNING_PATH, 'data', 'stock_prediction_model_rf_upgraded.joblib')
        self.weights_path = os.path.join(DEEP_LEARNING_PATH, 'data', 'optimal_weights.json')
        self.cache = get_cache()
        if USE_LOCAL_KIWOOM_DEEPLEARNING:
            print(f"모델 파일 경로: {self.model_path}")
            print(f"가중치 파일 경로: {self.weights_path}")
            print(f"모델 파일 존재: {os.path.exists(self.model_path)}")
            print(f"가중치 파일 존재: {os.path.exists(self.weights_path)}")
        
    def is_available(self):
        """kiwoomDeepLearning 모듈이 사용 가능한지 확인"""
        return os.path.exists(self.model_path) and os.path.exists(self.weights_path)
    
    def get_stock_analysis(self, analysis_date=None, force_realtime=False):
        """
        종목 분석 실행
        
        Args:
            analysis_date: 분석 기준일 (None이면 오늘)
            force_realtime: 실시간 분석 강제 실행 여부
            
        Returns:
            dict: 분석 결과
        """
        # 0) 원격 분석 서버 우선 사용
        if self.use_remote_server:
            try:
                from src.utils.deeplearning_client import DeepLearningClient
                # 원격 분석은 오래 걸릴 수 있으므로 timeout_seconds를 넉넉히 둠
                client = DeepLearningClient(timeout_seconds=1800)
                # analysis_date 미지정 시 서버가 '오늘' 기준으로 실행
                remote_result = client.run_analysis(analysis_date=analysis_date)
                # remote_result는 myKiwoom이 기대하는 포맷(success/data/analysis_result)을 그대로 반환하도록 계약
                return remote_result
            except Exception as e:
                # 원격 실패 시 로컬로 fallback 하면(윈도우) 모델 파일 미존재로 더 혼란스러워질 수 있어,
                # 원격 실패를 그대로 반환
                log_error(f"원격 분석 서버 호출 실패: {e}")
                return {
                    'success': False,
                    'message': f'원격 분석 서버 호출 실패: {str(e)}'
                }

        # 1) 로컬 분석 (기존 방식)
        if not self.is_available():
            error_message = 'kiwoomDeepLearning 모듈이 사용 불가능합니다. 모델 파일을 확인해주세요.'
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ❌ {error_message}")
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 📁 모델 파일 경로: {self.model_path}")
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 📁 가중치 파일 경로: {self.weights_path}")
            return {
                'success': False,
                'message': error_message
            }
        
        try:
            log_info("🔍 종목 분석을 시작합니다...")
            
            # 분석 기준일 설정 (오늘자부터 제일 가까운 거래일)
            if analysis_date is None:
                analysis_date = datetime.now().strftime('%Y-%m-%d')
            
            log_info(f"📅 분석 기준일: {analysis_date}")
            
            # 🔥 핵심 수정: 오늘 날짜이거나 실시간 강제 실행 시 캐시 무시
            today = datetime.now().strftime('%Y-%m-%d')
            is_today_analysis = analysis_date == today
            
            if force_realtime or is_today_analysis:
                log_info("🔄 실시간 분석을 실행합니다 (캐시 무시)")
                return self._run_realtime_analysis(analysis_date)
            
            # 과거 날짜 분석 시에만 캐시 확인
            log_info("📋 캐시된 분석 결과를 확인합니다...")
            cache_result = self._check_cache_analysis(analysis_date)
            if cache_result['success']:
                return cache_result
            
            # 캐시가 없으면 실시간 분석 실행
            log_info("🔄 캐시된 결과가 없어 실시간 분석을 실행합니다...")
            return self._run_realtime_analysis(analysis_date)
            
        except Exception as e:
            log_error(f"종목 분석 중 오류 발생: {e}")
            return {
                'success': False,
                'message': f'종목 분석 중 오류가 발생했습니다: {str(e)}'
            }
    
    def _check_cache_analysis(self, analysis_date):
        """캐시된 분석 결과 확인"""
        try:
            # JSON 파일 경로 확인
            cache_file_path = os.path.join(DEEP_LEARNING_PATH, 'cache', 'analysis_result.json')
            
            if not os.path.exists(cache_file_path):
                return {'success': False, 'message': '캐시 파일이 없습니다.'}
            
            # 파일 생성 시간 확인
            file_mtime = os.path.getmtime(cache_file_path)
            file_date = datetime.fromtimestamp(file_mtime).strftime('%Y-%m-%d')
            
            if file_date != analysis_date:
                log_info(f"📅 캐시 파일 날짜({file_date})와 요청 날짜({analysis_date})가 다릅니다.")
                return {'success': False, 'message': '캐시 파일 날짜 불일치'}
            
            # JSON 파일 로드
            import json
            with open(cache_file_path, 'r', encoding='utf-8') as f:
                cached_data = json.load(f)
            
            if not cached_data:
                return {'success': False, 'message': '캐시 파일이 비어있습니다.'}
            
            log_info(f"✅ 캐시에서 분석 결과를 로드했습니다. ({len(cached_data)}개 종목)")
            
            return {
                'success': True,
                'data': {
                    'analysis_date': analysis_date,
                    'total_stocks': len(cached_data),
                    'top_stocks': cached_data[:20],  # 상위 20개
                    'analysis_result': cached_data
                }
            }
            
        except Exception as e:
            log_error(f"캐시 분석 결과 확인 중 오류: {e}")
            return {'success': False, 'message': f'캐시 확인 중 오류: {str(e)}'}
    
    def _run_realtime_analysis(self, analysis_date):
        """실시간 분석 실행"""
        try:
            # 1. 종목 목록 가져오기
            log_info("📊 종목 목록을 가져오는 중...")
            try:
                stock_list_df = fetch_stock_list()
                log_info(f"종목 목록 조회 결과: {len(stock_list_df) if not stock_list_df.empty else 0}개 종목")
                if stock_list_df.empty:
                    return {
                        'success': False,
                        'message': '종목 목록을 가져올 수 없습니다.'
                    }
            except Exception as e:
                log_error(f"종목 목록 조회 중 오류: {e}")
                return {
                    'success': False,
                    'message': f'종목 목록 조회 중 오류가 발생했습니다: {str(e)}'
                }
            
            log_info(f"✅ {len(stock_list_df)}개 종목 목록 수신 완료")
            
            # 2. kiwoomDeepLearning의 메인 분석 로직 호출
            log_info("📈 kiwoomDeepLearning 메인 분석 로직 실행 중...")
            try:
                # kiwoomDeepLearning의 fetch_all_data 함수 import
                from data_fetcher import fetch_all_data
                
                # analysis_date를 datetime 객체로 변환
                if isinstance(analysis_date, str):
                    analysis_date_obj = datetime.strptime(analysis_date, '%Y-%m-%d')
                else:
                    analysis_date_obj = analysis_date
                
                # 전체 데이터 수집 (재무, 주가, 기술적 지표, 거시경제 데이터 포함)
                feature_df, actual_analysis_date = fetch_all_data(stock_list_df, analysis_date_obj)
                
                if feature_df.empty:
                    return {
                        'success': False,
                        'message': '데이터 수집에 실패했습니다.'
                    }
                
                log_info(f"✅ 전체 데이터 수집 완료: {len(feature_df)}개 종목")
                
                # 3. 팩터 점수 계산
                log_info("🎯 팩터 점수 계산 중...")
                scored_df = calculate_factor_scores(feature_df)
                
                # 4. ML 예측
                log_info("🤖 머신러닝 예측 중...")
                ml_df = predict_with_ml_model(scored_df)
                
                # 5. 최종 점수 계산
                log_info("📊 최종 점수 계산 중...")
                try:
                    result_df = calculate_final_score(ml_df)
                except Exception as e:
                    log_warning(f"앙상블 점수 계산 중 오류 발생 (계속 진행): {e}")
                    # 오류가 발생해도 기본 점수로 진행
                    result_df = ml_df.copy()
                    if 'final_score' not in result_df.columns:
                        result_df['final_score'] = 50.0  # 기본 점수
                    if '최종순위' not in result_df.columns:
                        result_df['최종순위'] = range(1, len(result_df) + 1)
                
                # 6. 종목명과 현재가 정보 추가 (누락된 경우)
                log_info("📋 종목명과 현재가 정보를 추가합니다...")
                if '종목명' not in result_df.columns or result_df['종목명'].isna().all():
                    # stock_list_df에서 종목명 정보 병합
                    result_df = pd.merge(result_df, stock_list_df[['종목코드', '종목명']], on='종목코드', how='left')
                    log_info("✅ 종목명 정보를 병합했습니다.")
                
                if '현재가' not in result_df.columns or result_df['현재가'].isna().all():
                    # feature_df에서 현재가 정보 병합
                    if '현재가' in feature_df.columns:
                        price_info = feature_df[['종목코드', '현재가']].drop_duplicates()
                        result_df = pd.merge(result_df, price_info, on='종목코드', how='left')
                        log_info("✅ 현재가 정보를 병합했습니다.")
                    else:
                        log_warning("⚠️ feature_df에 현재가 정보가 없습니다.")
                
                log_info("✅ 실시간 종목 분석이 완료되었습니다.")
                
                return {
                    'success': True,
                    'data': {
                        'analysis_date': actual_analysis_date.strftime('%Y-%m-%d') if actual_analysis_date else analysis_date.strftime('%Y-%m-%d'),
                        'total_stocks': len(result_df),
                        'top_stocks': result_df.head(20).to_dict('records'),
                        'analysis_result': result_df.to_dict('records')
                    }
                }
                
            except ImportError as e:
                log_error(f"kiwoomDeepLearning 모듈 import 실패: {e}")
                return {
                    'success': False,
                    'message': f'kiwoomDeepLearning 모듈을 불러올 수 없습니다: {str(e)}'
                }
            except Exception as e:
                log_error(f"분석 실행 중 오류: {e}")
                return {
                    'success': False,
                    'message': f'분석 실행 중 오류가 발생했습니다: {str(e)}'
                }
            
        except Exception as e:
            log_error(f"실시간 분석 중 오류 발생: {e}")
            return {
                'success': False,
                'message': f'실시간 분석 중 오류가 발생했습니다: {str(e)}'
            }
    
    
    def get_top_stocks(
        self,
        analysis_result,
        top_n=5,
        buy_universe_rank=None,
        rank_from=1,
        rank_to=None,
        exclude_bb_gt_1_2=True,
        exclude_rf_lgbm_gap_gt_0_22=True,
        exclude_upper_limit_gte_29=True,
        exclude_lower_limit_lte_m29=True,
        exclude_atr_ge_11=True,
        user_excluded_stocks=None,
        include_sell_candidates=None,
        sell_results=None,
        server_type=None,
        return_meta: bool = False,
        excluded_limit: int = 200,
    ):
        """
        매수 대상 종목 선정 (보유 종목 제외, 매도 예정 종목은 상위 매수고려대상에 추가)
        
        Args:
            analysis_result: 분석 결과
            top_n: 매수할 종목 수
            buy_universe_rank: (하위호환) 매수 끝 순위. rank_to 미지정 시 사용
            rank_from: 매수 시작 순위 (1-based)
            rank_to: 매수 끝 순위. 범위 밖은 리필하지 않음
            exclude_bb_gt_1_2: BB_Position > 1.2 이면 스킵 후 다음 순위 리필
            exclude_rf_lgbm_gap_gt_0_22: (RF−LGBM) > 0.22 이면 스킵 후 다음 순위 리필
            exclude_upper_limit_gte_29: 당일등락률 ≥ +29% (상한가) 이면 스킵 후 다음 순위 리필
            exclude_lower_limit_lte_m29: 당일등락률 ≤ -29% (하한가) 이면 스킵 후 다음 순위 리필
            exclude_atr_ge_11: ATRr_20 ≥ 11 이면 스킵 후 다음 순위 리필
            user_excluded_stocks: 사용자 지정 제외 종목코드 목록. 해당 종목은 스킵 후 다음 순위 리필
            include_sell_candidates: 매도 예정 종목 코드 리스트 (팝업에서 상위 매수고려대상에 추가)
            sell_results: 매도 주문 실행 결과 (성공한 종목만 보유종목에서 제거)
            
        Returns:
            list: 매수 대상 종목 리스트
        """
        # 순위 범위 정규화 (구설정 buy_universe_rank = 1~N)
        try:
            rank_from = int(rank_from) if rank_from is not None else 1
        except (TypeError, ValueError):
            rank_from = 1
        if rank_to is None:
            rank_to = buy_universe_rank if buy_universe_rank is not None else 15
        try:
            rank_to = int(rank_to) if rank_to is not None else 15
        except (TypeError, ValueError):
            rank_to = 15
        if rank_from < 1:
            rank_from = 1
        if rank_to < rank_from:
            rank_to = rank_from
        buy_universe_rank = rank_to  # meta/하위호환
        exclude_bb_gt_1_2 = bool(exclude_bb_gt_1_2)
        exclude_rf_lgbm_gap_gt_0_22 = bool(exclude_rf_lgbm_gap_gt_0_22)
        exclude_upper_limit_gte_29 = bool(exclude_upper_limit_gte_29)
        exclude_lower_limit_lte_m29 = bool(exclude_lower_limit_lte_m29)
        exclude_atr_ge_11 = bool(exclude_atr_ge_11)

        if not analysis_result.get('success'):
            return [] if not return_meta else {
                "selected": [],
                "excluded_candidates": [],
                "excluded_summary": {"reason_counts": {}, "total_excluded": 0},
                "meta": {"message": "analysis_result.success == False"},
            }
        
        try:
            def _norm_code(v) -> str:
                """
                종목코드 정규화:
                - 'A' 프리픽스 제거
                - 숫자만 있으면 6자리 zfill (선행 0 보존)
                - 문자 포함(예: 우선주 코드 '00088K')은 대문자로 유지
                """
                s = str(v or "").strip()
                if s.startswith("A") and len(s) > 1:
                    s = s[1:]
                s = s.strip()
                if s.isdigit():
                    return s.zfill(6)
                return s.upper()

            raw_records = analysis_result.get('data', {}).get('analysis_result', [])
            result_df = pd.DataFrame(raw_records)

            # 필수 컬럼이 없으면 방어적으로 처리
            required_cols = ['종목코드']
            for c in required_cols:
                if c not in result_df.columns:
                    if not return_meta:
                        return []
                    return {
                        "selected": [],
                        "excluded_candidates": [],
                        "excluded_summary": {"reason_counts": {"missing_required_columns": 1}, "total_excluded": 0},
                        "meta": {"missing_columns": required_cols, "columns": list(result_df.columns)},
                    }
            
            # 종목코드 정규화 컬럼 추가(내부 매칭용)
            try:
                result_df["__norm_code"] = result_df["종목코드"].apply(_norm_code)
            except Exception:
                # 최후의 방어
                result_df["__norm_code"] = result_df["종목코드"].astype(str).map(_norm_code)

            # 제외할 종목 목록 준비 (보유 종목만 제외)
            exclude_stocks = set()
            
            # 1. 보유 종목 조회 (실패해도 계속 진행)
            try:
                held_stocks = self._get_held_stocks(server_type=server_type)
                if held_stocks:
                    exclude_stocks.update({_norm_code(x) for x in held_stocks})
                    log_info(f"📋 보유 종목 {len(held_stocks)}개를 매수 대상에서 제외합니다.")
                else:
                    log_info("📋 보유 종목이 없거나 조회에 실패했습니다.")
            except Exception as e:
                log_warning(f"보유 종목 조회 중 오류 발생 (계속 진행): {e}")
            
            # 2. 매도 후 보유종목 계산 (팝업에서 사용)
            final_exclude_stocks = exclude_stocks.copy() if exclude_stocks else set()
            
            if include_sell_candidates:
                # 매도 주문 결과가 있으면 성공한 종목만 제거, 없으면 예정 종목 모두 제거
                if sell_results and sell_results.get('details'):
                    # 매도 주문 성공한 종목만 보유종목에서 제거
                    successful_sell_stocks = set()
                    for detail in sell_results['details']:
                        if detail.get('status') == '성공':
                            stock_code = detail.get('stock_code', '')
                            successful_sell_stocks.add(_norm_code(stock_code))
                    
                    for stock_code in include_sell_candidates:
                        norm_code = _norm_code(stock_code)
                        if norm_code in successful_sell_stocks and norm_code in final_exclude_stocks:
                            final_exclude_stocks.remove(norm_code)
                            log_info(f"📉 매도 성공 종목 {norm_code}를 보유종목에서 제거 (매도 후 보유종목 계산)")
                        elif norm_code in final_exclude_stocks:
                            log_info(f"📉 매도 실패 종목 {norm_code}는 보유종목에 그대로 유지")
                else:
                    # 매도 주문 결과가 없으면 예정 종목 모두 제거 (기존 로직)
                    for stock_code in include_sell_candidates:
                        norm_code = _norm_code(stock_code)
                        if norm_code in final_exclude_stocks:
                            final_exclude_stocks.remove(norm_code)
                            log_info(f"📉 매도 예정 종목 {norm_code}를 보유종목에서 제거 (매도 후 보유종목 계산)")
            
            # 3. 매도 후 보유종목을 DataFrame에서 필터링
            excluded_reason_map = {}  # stock_code -> reason
            for sc in final_exclude_stocks:
                excluded_reason_map[_norm_code(sc)] = "held_stock"

            working_df = result_df.copy()

            # Exclude_Rank 컬럼이 있는 경우는 제외 처리(모델이 미리 걸러야 하는 종목)
            if 'Exclude_Rank' in working_df.columns:
                try:
                    # bool/str 혼재 가능성 방어
                    ex_mask = working_df['Exclude_Rank'].astype(str).str.lower().isin(['true', '1', 'yes', 'y'])
                except Exception:
                    ex_mask = False
                if isinstance(ex_mask, (pd.Series,)):
                    for sc in working_df.loc[ex_mask, '__norm_code'].astype(str).tolist():
                        excluded_reason_map[_norm_code(sc)] = "Exclude_Rank"
                    working_df = working_df[~ex_mask]

            if final_exclude_stocks:
                working_df = working_df[~working_df['__norm_code'].astype(str).isin({str(_norm_code(x)) for x in final_exclude_stocks})]
                log_info(f"✅ 매도 후 보유 종목 {len(final_exclude_stocks)}개 제외 후 {len(working_df)}개 종목이 남았습니다.")
            else:
                log_info("📋 제외할 보유 종목이 없습니다.")
            
            # 매수 대상 범위 내에서 상위 N개 선택
            # 최종순위가 없는 데이터는 방어적으로 제외(사유 기록)
            if '최종순위' not in working_df.columns:
                if not return_meta:
                    return []
                return {
                    "selected": [],
                    "excluded_candidates": [],
                    "excluded_summary": {"reason_counts": {"missing_rank_column": 1}, "total_excluded": 0},
                    "meta": {"columns": list(working_df.columns)},
                }

            # rank 파싱 실패 방어
            try:
                working_df = working_df.copy()
                working_df['__rank'] = pd.to_numeric(working_df['최종순위'], errors='coerce')
            except Exception:
                working_df['__rank'] = np.nan

            if working_df['__rank'].isna().all():
                if not return_meta:
                    return []
                return {
                    "selected": [],
                    "excluded_candidates": [],
                    "excluded_summary": {"reason_counts": {"rank_parse_failed": 1}, "total_excluded": 0},
                    "meta": {},
                }

            working_df = working_df.sort_values('__rank', ascending=True, kind='mergesort')
            in_universe_mask = (working_df['__rank'] >= float(rank_from)) & (working_df['__rank'] <= float(rank_to))
            universe_df = working_df[in_universe_mask].copy()
            out_universe_df = working_df[~in_universe_mask].copy()

            # universe 밖은 너무 많을 수 있으므로 요약 위주(샘플만)
            for sc in out_universe_df['__norm_code'].astype(str).tolist()[:max(0, int(excluded_limit) // 4)]:
                excluded_reason_map.setdefault(_norm_code(sc), "rank_out_of_universe")

            # BB / RF−LGBM 갭 / 상·하한가 / ATR 제외 후 top_n까지 다음 순위 리필 (백테와 동일)
            if exclude_bb_gt_1_2 and 'BB_Position' not in universe_df.columns:
                log_warning("⚠️ BB_Position 컬럼이 분석 결과에 없어 BB>1.2 제외를 건너뜁니다. (분석 서버 재실행 필요)")
            if exclude_atr_ge_11 and 'ATRr_20' not in universe_df.columns:
                log_warning("⚠️ ATRr_20 컬럼이 분석 결과에 없어 ATRr20≥11 제외를 건너뜁니다. (분석 서버 재실행 필요)")
            need_daily_change = exclude_upper_limit_gte_29 or exclude_lower_limit_lte_m29
            has_price_cols = ('현재가' in universe_df.columns) and ('전날종가' in universe_df.columns)
            if need_daily_change and not has_price_cols:
                log_warning("⚠️ 현재가/전날종가 컬럼이 분석 결과에 없어 상·하한가 제외를 건너뜁니다. (분석 서버 재실행 필요)")

            def _daily_change_pct_from_row(row_obj):
                """분석결과 현재가/전날종가로 당일 등락률(%) 계산. 불가 시 None."""
                try:
                    cur = row_obj.get('현재가') if hasattr(row_obj, 'get') else row_obj['현재가']
                    prev = row_obj.get('전날종가') if hasattr(row_obj, 'get') else row_obj['전날종가']
                    if pd.isna(cur) or pd.isna(prev):
                        return None
                    cur_f = float(cur)
                    prev_f = float(prev)
                    if prev_f <= 0:
                        return None
                    return (cur_f / prev_f - 1.0) * 100.0
                except (TypeError, ValueError, KeyError):
                    return None

            user_excluded_set = {_norm_code(x) for x in (user_excluded_stocks or []) if x}

            selected_codes = []
            selected_records = []
            for _, row in universe_df.iterrows():
                if len(selected_records) >= int(top_n):
                    break
                sc = _norm_code(row.get('__norm_code') or row.get('종목코드', ''))
                if sc in user_excluded_set:
                    excluded_reason_map.setdefault(sc, "user_excluded")
                    continue
                if exclude_bb_gt_1_2 and 'BB_Position' in row.index:
                    try:
                        _bb = row.get('BB_Position')
                        if pd.notna(_bb) and float(_bb) > 1.2:
                            excluded_reason_map.setdefault(sc, "bb_gt_1_2")
                            continue
                    except (TypeError, ValueError):
                        pass
                if exclude_rf_lgbm_gap_gt_0_22 and ('ml_pred_proba' in row.index) and ('lgbm_pred_proba' in row.index):
                    try:
                        _ml = row.get('ml_pred_proba')
                        _lg = row.get('lgbm_pred_proba')
                        if pd.notna(_ml) and pd.notna(_lg) and (float(_ml) - float(_lg)) > 0.22:
                            excluded_reason_map.setdefault(sc, "rf_lgbm_gap_gt_0_22")
                            continue
                    except (TypeError, ValueError):
                        pass
                if need_daily_change and has_price_cols:
                    daily_pct = _daily_change_pct_from_row(row)
                    if daily_pct is not None:
                        if exclude_upper_limit_gte_29 and daily_pct >= 29.0:
                            excluded_reason_map.setdefault(sc, "upper_limit_gte_29")
                            continue
                        if exclude_lower_limit_lte_m29 and daily_pct <= -29.0:
                            excluded_reason_map.setdefault(sc, "lower_limit_lte_m29")
                            continue
                if exclude_atr_ge_11 and 'ATRr_20' in row.index:
                    try:
                        _atr = row.get('ATRr_20')
                        if pd.notna(_atr) and float(_atr) >= 11.0:
                            excluded_reason_map.setdefault(sc, "atr_ge_11")
                            continue
                    except (TypeError, ValueError):
                        pass
                rec = row.to_dict()
                rec.pop("__norm_code", None)
                rec.pop("__rank", None)
                selected_codes.append(sc)
                selected_records.append(rec)

            # universe 안이지만 미선택(not_in_top_n / 필터 스킵 외) 기록
            selected_set = set(selected_codes)
            for _, row in universe_df.iterrows():
                sc = _norm_code(row.get('__norm_code') or row.get('종목코드', ''))
                if sc in selected_set:
                    continue
                if sc in excluded_reason_map:
                    continue
                excluded_reason_map.setdefault(sc, "not_in_top_n")

            if not return_meta:
                return selected_records

            # excluded_candidates 생성(사유 맵에 있는 것만; 상한 적용)
            excluded_rows = []
            # 빠르게 조회할 수 있도록 dict로
            by_code = {}
            try:
                for row in result_df.to_dict('records'):
                    sc = _norm_code(row.get('__norm_code') or row.get('종목코드', ''))
                    if sc:
                        by_code[sc] = row
            except Exception:
                by_code = {}

            reason_counts = {}
            for sc, reason in excluded_reason_map.items():
                sc = _norm_code(sc)
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
                row = (by_code.get(sc, {}) or {}).copy()
                row.pop("__norm_code", None)
                row.pop("__rank", None)

                # ✅ “분석 서버에서 받아온 원본 row”를 최대한 그대로 보여주기 위해, row 전체 + reason을 붙인다.
                # row를 못 찾는 경우에도 최소한 코드/사유는 남긴다.
                if not row:
                    row = {"종목코드": sc}
                row.setdefault("종목코드", sc)
                row["reason"] = reason
                excluded_rows.append(row)

            excluded_rows = excluded_rows[:int(excluded_limit)]

            meta = {
                "top_n": int(top_n),
                "rank_from": int(rank_from),
                "rank_to": int(rank_to),
                "buy_universe_rank": int(buy_universe_rank),
                "exclude_bb_gt_1_2": bool(exclude_bb_gt_1_2),
                "exclude_rf_lgbm_gap_gt_0_22": bool(exclude_rf_lgbm_gap_gt_0_22),
                "exclude_upper_limit_gte_29": bool(exclude_upper_limit_gte_29),
                "exclude_lower_limit_lte_m29": bool(exclude_lower_limit_lte_m29),
                "exclude_atr_ge_11": bool(exclude_atr_ge_11),
                "user_excluded_stocks": sorted(user_excluded_set),
                "total_input": int(len(result_df)),
                "total_after_filters": int(len(working_df)),
                "total_universe": int(len(universe_df)),
                "total_selected": int(len(selected_records)),
                "excluded_limit": int(excluded_limit),
            }

            return {
                "selected": selected_records,
                "excluded_candidates": excluded_rows,
                "excluded_summary": {
                    "reason_counts": reason_counts,
                    "total_excluded": int(sum(reason_counts.values())),
                },
                "meta": meta,
            }
            
        except Exception as e:
            log_error(f"매수 대상 선정 중 오류 발생: {e}")
            return [] if not return_meta else {
                "selected": [],
                "excluded_candidates": [],
                "excluded_summary": {"reason_counts": {"exception": 1}, "total_excluded": 0},
                "meta": {"error": str(e)},
            }
    
    def _get_held_stocks(self, server_type=None):
        """보유 종목 조회"""
        try:
            from src.api.account import KiwoomAccount
            
            # 현재 서버 타입에 맞는 API 인스턴스 사용
            if server_type not in ['mock', 'real']:
                from src.utils.server_manager import get_current_server
                server_type = get_current_server()
            kiwoom_account = KiwoomAccount(server_type)
            
            # 인증 상태 확인
            from src.api.auth import KiwoomAuth
            auth = KiwoomAuth(server_type)
            if not auth.is_token_valid():
                log_warning(f"키움 API 인증이 필요합니다. (서버: {server_type})")
                return []
            
            # 보유 종목 정보 조회
            balance_result = kiwoom_account.get_account_balance_detail()
            
            if not balance_result:
                log_warning("보유 종목 정보 조회 결과가 None입니다.")
                return []
            elif not balance_result.get('success'):
                error_msg = balance_result.get('message', '알 수 없는 오류')
                error_code = balance_result.get('error_code', 'UNKNOWN')
                full_response = balance_result.get('full_response', {})
                log_warning(f"보유 종목 정보 조회 실패: [{error_code}] {error_msg}")
                log_warning(f"전체 API 응답: {full_response}")
                return []
            
            # 보유 수량이 있는 종목만 필터링
            held_stocks = []
            if balance_result.get('acnt_evlt_remn_indv_tot'):
                for stock in balance_result['acnt_evlt_remn_indv_tot']:
                    stock_code = stock.get('stk_cd')
                    stock_name = stock.get('stk_nm')
                    qty = int(stock.get('rmnd_qty', 0))
                    
                    if qty > 0:  # 보유 수량이 있는 경우
                        # 종목코드에서 A 접두사 제거 (6자리 숫자만 사용)
                        clean_stock_code = stock_code.replace('A', '') if stock_code.startswith('A') else stock_code
                        held_stocks.append(clean_stock_code)
                        log_info(f"📋 보유 종목: {stock_name}({stock_code} → {clean_stock_code}) - {qty}주")
            
            log_info(f"📋 총 보유 종목 수: {len(held_stocks)}개")
            return held_stocks
            
        except Exception as e:
            log_error(f"보유 종목 조회 중 오류: {e}")
            return []


# 전역 인스턴스
deep_learning_analyzer = DeepLearningAnalyzer()
