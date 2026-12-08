"""Giai đoạn 1 - Huấn luyện, chọn mô hình, kiểm định ngoài và đóng gói Prediction Engine.

Quy trình (mọi quyết định đều dựa trên dữ liệu phát triển 2019-2023; năm 2025 chỉ mở một lần ở bước cuối):

1. Chia 5 fold theo vùng đô thị (không vùng nào nằm ở hai fold).
2. Với từng mô hình: tinh chỉnh bằng Optuna (fold riêng, cũng theo vùng) -> chấm 5 fold -> huấn luyện lại trên
   toàn bộ dữ liệu phát triển. Kết quả từng mô hình được lưu đệm nên chạy lại không mất công.
3. Ghép mô hình (trung bình logit, stacking chéo fold) làm đối chứng.
4. Chọn mô hình theo luật đã ấn định trước (xem ``select``), rồi tinh chỉnh sâu thêm cho riêng mô hình được
   chọn (xem ``_refine``) - chỉ nhận bộ tham số mới nếu điểm kiểm định chéo cao hơn.
5. Chọn hai ngưỡng trên dự đoán ngoài mẫu, rồi mới chấm trên dữ liệu năm 2025.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression

from . import __version__, config, evaluation
from .data import Split, load_splits
from .formatting import pct, vi_number
from .modeling import (
    BASELINE_MODEL,
    DEEP_MODELS,
    MODEL_SPECS,
    MONOTONE_LADDER,
    TREE_MODELS,
    CVResult,
    cross_validate,
    fit_model,
    grouped_folds,
    positive_proba,
    tune,
)
from .prediction_engine import PredictionEngine
from .schema import FEATURE_NAMES, FEATURES

CACHE_DIR = config.MODELS_DIR / "cache"
MONOTONE_TOLERANCE = 0.001   # bản ràng buộc đơn điệu được ưu tiên nếu kém bản cây tốt nhất không quá mức này
# Ghi chú minh bạch về lần sửa luật chọn (in nguyên văn vào model card).
LADDER_AMENDMENT = (
    "Luật ban đầu chỉ có một mức ràng buộc (10 yếu tố). Sau khi kiểm định chéo cho thấy mức đó vượt dung sai, "
    "mức 'chỉ ràng buộc 3 biến ô nhiễm' được bổ sung - vì bản không ràng buộc có thể học ngược y văn đúng ở nhóm "
    "biến môi trường (tín hiệu yếu, đo ở cấp vùng). Khi soi kết quả trên hồ sơ mẫu, bản 3 biến đó cho con số giảm "
    "khi tuổi tăng ở hồ sơ có rất nhiều bệnh nền (dữ liệu khảo sát có những người trẻ trả lời 'có' cho mọi câu "
    "hỏi), nên mức 'tuổi + 3 biến ô nhiễm' được bổ sung vào giữa. Dung sai 0,001 giữ nguyên qua cả hai lần sửa; "
    "quyết định chỉ dựa trên kết quả kiểm định chéo của dữ liệu phát triển, kết quả năm 2025 không tham gia."
)
REFINE_TRIALS = 24           # vòng tinh chỉnh sâu: số phép thử Optuna thêm cho riêng mô hình được chọn
FAST_ROWS = 120_000          # chế độ nhanh: lấy mẫu con để có mô hình trong vài phút (kiểm thử, chạy thử)

Logger = Callable[[str], None]


def _say(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _logit(proba: np.ndarray) -> np.ndarray:
    clipped = np.clip(proba, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped))


def _sigmoid(value: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-value))


@dataclass
class Candidate:
    key: str
    label: str
    family: str                      # linear | tree | deep | ensemble
    params: dict[str, Any]
    tuned: bool
    cv: CVResult
    test_proba: np.ndarray
    seconds: float = 0.0
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def row(self, y_test) -> dict[str, Any]:
        test = evaluation.ranking_metrics(y_test, self.test_proba)
        return {"key": self.key, "model": self.label, "family": self.family, "tuned": self.tuned,
                **{f"cv_{k}": v for k, v in self.cv.summary().items()},
                **{f"test_{k}": v for k, v in test.items()}, "minutes": round(self.seconds / 60, 1)}


# --- Từng mô hình: tinh chỉnh -> kiểm định chéo -> huấn luyện lại ---------------
def _fingerprint(dev: Split, fast: bool) -> str:
    stamp = (f"{len(dev)}|{int(dev.y.sum())}|{fast}|{config.CV_FOLDS}|{config.TUNING_FOLDS}|"
             f"{config.OPTUNA_TRIALS}|{FEATURE_NAMES}")
    return hashlib.sha256(stamp.encode()).hexdigest()[:12]


def _candidate(key: str, dev: Split, test: Split, folds, fast: bool, log: Logger,
               warm: dict[str, Any] | None = None, suffix: str = "", trials: int | None = None,
               sampler_seed: int | None = None) -> Candidate:
    """``suffix``/``trials``/``sampler_seed`` chỉ dùng cho vòng tinh chỉnh sâu (lưu đệm riêng, không ghi đè vòng đầu)."""
    spec = MODEL_SPECS[key]
    cache = CACHE_DIR / f"{key}{suffix}.joblib"
    stamp = _fingerprint(dev, fast)
    if cache.exists():
        saved = joblib.load(cache)
        if saved.get("stamp") == stamp:
            log(f"{spec.label}: dùng kết quả đã lưu đệm")
            return saved["candidate"]
    started = time.time()
    params: dict[str, Any] = {}
    tuned = False
    if spec.space is not None and not fast:
        # Kết quả tinh chỉnh được ghi lại ngay: nếu bước kiểm định chéo phía sau bị ngắt (hết bộ nhớ) thì lần
        # chạy lại không phải tinh chỉnh lại từ đầu.
        tuned_file = CACHE_DIR / f"{key}{suffix}.tuned.joblib"
        ticket = {"stamp": stamp, "trials": trials or spec.trials, "sampler_seed": sampler_seed}
        saved = joblib.load(tuned_file) if tuned_file.exists() else {}
        if all(saved.get(name) == value for name, value in ticket.items()):
            params, best = saved["params"], saved["best"]
            log(f"{spec.label}: dùng lại tham số đã tinh chỉnh ở lần chạy trước {params} "
                f"(AUC-PR tinh chỉnh {best:.4f})")
        else:
            log(f"{spec.label}: tinh chỉnh bằng Optuna ({trials or spec.trials} phép thử, "
                f"{config.TUNING_FOLDS} fold theo vùng)")
            params, best = tune(spec, dev.X, dev.y, dev.groups, n_trials=trials, log=log, warm=warm,
                                sampler_seed=sampler_seed)
            joblib.dump({**ticket, "params": params, "best": best}, tuned_file)
            log(f"{spec.label}: tham số tốt nhất {params} (AUC-PR tinh chỉnh {best:.4f})")
        tuned = True
    if spec.family == "deep" and fast:
        params = {"max_epochs": 4}
    log(f"{spec.label}: kiểm định chéo {len(folds)} fold theo vùng")
    cv = cross_validate(lambda: spec.make(params), dev.X, dev.y, folds, log=log)
    log(f"{spec.label}: huấn luyện lại trên toàn bộ dữ liệu phát triển")
    model = fit_model(spec.make(params), dev.X, dev.y)
    candidate = Candidate(key=key, label=spec.label, family=spec.family, params=params, tuned=tuned, cv=cv,
                          test_proba=positive_proba(model, test.X), seconds=time.time() - started, note=spec.note)
    if spec.family == "deep":
        candidate.extra = {"device": model.device_, "best_epoch": model.best_epoch_, "history": model.history_}
    summary = cv.summary()
    log(f"{spec.label}: AUC-PR {summary['auc_pr_mean']:.4f} ± {summary['auc_pr_std']:.4f}, "
        f"ROC-AUC {summary['roc_auc_mean']:.4f} ({candidate.seconds / 60:.1f} phút)")
    candidate.extra = {**candidate.extra, "model_file": f"{key}{suffix}.model.joblib"}
    joblib.dump(model, CACHE_DIR / candidate.extra["model_file"], compress=3)
    joblib.dump({"stamp": stamp, "candidate": candidate}, cache, compress=3)
    return candidate


def _model_file(candidate: Candidate) -> str:
    return candidate.extra.get("model_file", f"{candidate.key}.model.joblib")


def _refine(chosen: Candidate, dev: Split, test: Split, folds, log: Logger) -> Candidate | None:
    """Vòng tinh chỉnh sâu cho riêng mô hình được chọn.

    Thêm ``REFINE_TRIALS`` phép thử Optuna, khởi động từ bộ tham số tốt nhất của vòng đầu và dùng hạt giống lấy
    mẫu khác để thăm dò vùng mới; chấm lại 5 fold theo vùng. Trả về ứng viên mới, hoặc ``None`` nếu mô hình
    không có không gian tìm kiếm. Việc có nhận kết quả mới hay không do ``run`` quyết định.
    """
    if MODEL_SPECS[chosen.key].space is None or not chosen.tuned:
        return None
    log(f"Tinh chỉnh sâu {chosen.label}: thêm {REFINE_TRIALS} phép thử, khởi động từ bộ tham số tốt nhất vòng đầu")
    return _candidate(chosen.key, dev, test, folds, False, log, warm=chosen.params, suffix=".refined",
                      trials=REFINE_TRIALS, sampler_seed=config.RANDOM_STATE + 101)


# --- Ghép mô hình --------------------------------------------------------------
def _fold_frame(y, oof: np.ndarray, folds) -> pd.DataFrame:
    rows = []
    for fold, (_, valid_idx) in enumerate(folds):
        rows.append({"fold": fold, "n": len(valid_idx), "strokes": int(y.iloc[valid_idx].sum()),
                     **evaluation.ranking_metrics(y.iloc[valid_idx], oof[valid_idx])})
    return pd.DataFrame(rows)


def _blend(members: list[Candidate], dev: Split, folds) -> Candidate:
    """Trung bình logit với trọng số bằng nhau - không có tham số nào được học nên không thể quá khớp."""
    oof = _sigmoid(np.mean([_logit(m.cv.oof) for m in members], axis=0))
    test = _sigmoid(np.mean([_logit(m.test_proba) for m in members], axis=0))
    return Candidate(key="blend", label="Trung bình logit: " + " + ".join(m.label for m in members),
                     family="ensemble", params={"members": [m.key for m in members]}, tuned=False,
                     cv=CVResult(oof=oof, folds=_fold_frame(dev.y, oof, folds)), test_proba=test,
                     note="Ghép mô hình cây tốt nhất với mô hình học sâu tốt nhất.")


def _stack(members: list[Candidate], dev: Split, folds) -> Candidate:
    """Stacking: hồi quy logistic trên logit của mọi mô hình cơ sở, học *chéo fold*.

    Ở mỗi fold, bộ trộn chỉ học từ dự đoán ngoài mẫu của các fold còn lại rồi chấm trên fold đó.
    """
    Z = np.column_stack([_logit(m.cv.oof) for m in members])
    Z_test = np.column_stack([_logit(m.test_proba) for m in members])
    oof = np.zeros(len(dev))
    for train_idx, valid_idx in folds:
        mixer = LogisticRegression(C=1.0, max_iter=1000).fit(Z[train_idx], dev.y.iloc[train_idx])
        oof[valid_idx] = mixer.predict_proba(Z[valid_idx])[:, 1]
    mixer = LogisticRegression(C=1.0, max_iter=1000).fit(Z, dev.y)
    weights = {m.key: round(float(w), 3) for m, w in zip(members, mixer.coef_[0])}
    return Candidate(key="stack", label=f"Stacking {len(members)} mô hình", family="ensemble",
                     params={"weights": weights}, tuned=False,
                     cv=CVResult(oof=oof, folds=_fold_frame(dev.y, oof, folds)),
                     test_proba=mixer.predict_proba(Z_test)[:, 1],
                     note="Hồi quy logistic trộn dự đoán của mọi mô hình cơ sở (học chéo fold).")


# --- Luật chọn mô hình ---------------------------------------------------------
def select(candidates: dict[str, Candidate], y_dev, fast: bool = False) -> dict[str, Any]:
    """Áp dụng luật chọn mô hình đã ấn định trước khi xem kết quả.

    1. Mô hình triển khai phải thuộc họ cây: doanh nghiệp cần lời giải thích TreeSHAP *chính xác* cho từng hồ
       sơ và một mô hình chạy nhẹ trên CPU. Chọn mô hình cây có AUC-PR kiểm định chéo cao nhất.
    2. Bậc thang ràng buộc đơn điệu (``modeling.MONOTONE_LADDER``, mức chặt nhất trước: 10 yếu tố -> tuổi + 3
       biến ô nhiễm -> chỉ 3 biến ô nhiễm). Chọn mức chặt nhất mà AUC-PR kém mô hình ở bước 1 không quá 0,001:
       bản ràng buộc không thể học ngược y văn ở các yếu tố đó, nên mô phỏng "nếu... thì" luôn đi đúng hướng.
       Không mức nào đạt thì giữ mô hình ở bước 1. (Hai mức sau được bổ sung sau khi xem kết quả kiểm định chéo
       và soi hồ sơ mẫu - xem ``LADDER_AMENDMENT``.)
    3. Học sâu và mô hình ghép là đối chứng. Nếu ứng viên tốt nhất trong số đó hơn mô hình được chọn từ 0,005
       AUC-PR trở lên với khoảng tin cậy 95% không chứa 0 thì báo cáo ghi nhận "còn dư địa" - không âm thầm
       đổi mô hình triển khai.
    """
    trees = {k: c for k, c in candidates.items() if k in TREE_MODELS}
    ranking = sorted(trees, key=lambda k: trees[k].cv.summary()["auc_pr_mean"], reverse=True)
    best_tree = ranking[0]
    best_score = trees[best_tree].cv.summary()["auc_pr_mean"]
    chosen, reason = best_tree, "mô hình cây có AUC-PR kiểm định chéo cao nhất"
    ladder: list[dict[str, Any]] = []
    for key, constrained in MONOTONE_LADDER.items():
        if key in trees:
            gap = best_score - trees[key].cv.summary()["auc_pr_mean"]
            ladder.append({"key": key, "label": trees[key].label, "features": len(constrained), "gap": float(gap),
                           "within": bool(gap <= MONOTONE_TOLERANCE)})
    accepted = next((step for step in ladder if step["within"]), None)
    if accepted is not None:
        chosen = accepted["key"]
        if chosen == best_tree:
            reason = (f"mô hình cây có AUC-PR kiểm định chéo cao nhất, đồng thời bị cấm học ngược y văn ở "
                      f"{accepted['features']} yếu tố")
        else:
            reason = (f"kém {trees[best_tree].label} chỉ {vi_number(accepted['gap'], 4)} AUC-PR (trong dung sai "
                      f"{vi_number(MONOTONE_TOLERANCE, 3)} đã ấn định) nhưng bị cấm học ngược y văn ở "
                      f"{accepted['features']} yếu tố")
        rejected = [step for step in ladder if not step["within"] and step["features"] > accepted["features"]]
        if rejected:
            reason += "; " + ", ".join(f"mức chặt hơn ({step['label']}) kém {vi_number(step['gap'], 4)}"
                                       for step in rejected) + " nên vượt dung sai"
    challengers = {k: c for k, c in candidates.items() if c.family in ("deep", "ensemble")}
    result: dict[str, Any] = {"chosen": chosen, "reason": reason, "best_tree": best_tree,
                              "tree_ranking": ranking, "headroom": False, "ladder": ladder,
                              "tolerance": MONOTONE_TOLERANCE, "amendment": LADDER_AMENDMENT}
    if challengers:
        top = max(challengers, key=lambda k: challengers[k].cv.summary()["auc_pr_mean"])
        delta = evaluation.paired_bootstrap_delta(y_dev, challengers[top].cv.oof, candidates[chosen].cv.oof,
                                                  n_boot=60 if fast else 300)
        result.update({
            "challenger": top, "challenger_label": challengers[top].label, "challenger_delta": delta,
            "headroom": bool(delta["auc_pr"]["delta"] >= config.SWITCH_MARGIN and delta["auc_pr"]["ci_lower"] > 0),
        })
    return result


# --- Hồ sơ nền cho SHAP --------------------------------------------------------
def _background(X: pd.DataFrame, proba: np.ndarray, size: int = config.SHAP_BACKGROUND_SIZE) -> pd.DataFrame:
    """Chọn hồ sơ nền trải đều theo phân vị nguy cơ, để mức nền của SHAP khớp nguy cơ trung bình của quần thể."""
    order = np.argsort(proba, kind="stable")
    picks = order[np.linspace(0, len(order) - 1, size).round().astype(int)]
    return X.iloc[picks].reset_index(drop=True)


# --- Chạy toàn bộ --------------------------------------------------------------
def _load(fast: bool, log: Logger):
    """Dữ liệu phát triển, dữ liệu kiểm định ngoài và các fold chấm điểm - dùng chung cho ``run`` và ``prepare``."""
    config.ensure_dirs()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dev, test = load_splits()
    if fast:
        rng = np.random.default_rng(config.RANDOM_STATE)
        keep = np.sort(rng.choice(len(dev), min(FAST_ROWS, len(dev)), replace=False))
        dev = Split(dev.X.iloc[keep].reset_index(drop=True), dev.y.iloc[keep].reset_index(drop=True),
                    dev.groups[keep], dev.year[keep], dev.extra.iloc[keep].reset_index(drop=True))
    folds = grouped_folds(dev.y, dev.groups, n_splits=3 if fast else config.CV_FOLDS)
    log(f"Dữ liệu phát triển: {len(dev):,} hồ sơ, {int(dev.y.sum()):,} ca đột quỵ, {len(set(dev.groups))} vùng đô thị; "
        f"kiểm định ngoài 2025: {len(test):,} hồ sơ, {int(test.y.sum()):,} ca")
    return dev, test, folds


def _warm_start(key: str, dev: Split, fast: bool, known: dict[str, Candidate]) -> dict[str, Any] | None:
    """Các bản ràng buộc khởi động từ bộ tham số tốt nhất của LightGBM (trong bộ nhớ hoặc trong tệp lưu đệm)."""
    if key not in MONOTONE_LADDER:
        return None
    if "lightgbm" in known:
        return known["lightgbm"].params
    cache = CACHE_DIR / "lightgbm.joblib"
    if cache.exists():
        saved = joblib.load(cache)
        if saved.get("stamp") == _fingerprint(dev, fast):
            return saved["candidate"].params
    return None


def prepare(keys: list[str], fast: bool = False, log: Logger = _say) -> dict[str, Candidate]:
    """Huấn luyện và lưu đệm một số ứng viên, không chọn mô hình và không ghi engine.

    Dùng để chạy song song nhiều tiến trình (mỗi tiến trình một nhóm mô hình); ``run`` sau đó đọc lại toàn bộ từ
    bộ lưu đệm. Hai tiến trình không được nhận cùng một mô hình.
    """
    unknown = [key for key in keys if key not in MODEL_SPECS]
    if unknown:
        raise ValueError(f"Không có mô hình: {', '.join(unknown)}. Chọn trong: {', '.join(MODEL_SPECS)}.")
    dev, test, folds = _load(fast, log)
    done: dict[str, Candidate] = {}
    for key in keys:
        done[key] = _candidate(key, dev, test, folds, fast, log, warm=_warm_start(key, dev, fast, done))
    return done


def refine(log: Logger = _say) -> Candidate | None:
    """Chạy trước vòng tinh chỉnh sâu ở một tiến trình riêng, ngay khi mọi mô hình cây đã có trong bộ lưu đệm.

    Luật chọn (bước 1-2) chỉ nhìn các mô hình cây, nên không cần đợi học sâu xong. Kết quả nằm trong bộ lưu đệm
    (``<mô hình>.refined.joblib``); ``run`` sẽ đọc lại và tự quyết định nhận hay không.
    """
    dev, test, folds = _load(False, log)
    stamp, trees = _fingerprint(dev, False), {}
    for key in TREE_MODELS:
        cache = CACHE_DIR / f"{key}.joblib"
        saved = joblib.load(cache) if cache.exists() else {}
        if saved.get("stamp") != stamp:
            raise RuntimeError(f"Chưa có kết quả lưu đệm của {MODEL_SPECS[key].label}; hãy huấn luyện nó trước.")
        trees[key] = saved["candidate"]
    chosen = trees[select(trees, dev.y)["chosen"]]
    log(f"Mô hình được chọn theo luật (chỉ xét họ cây): {chosen.label}")
    return _refine(chosen, dev, test, folds, log)


def attach_peers(fast: bool = False, log: Logger = _say) -> PredictionEngine:
    """Gắn bảng "người cùng giới, cùng lứa tuổi" vào engine đã lưu mà không huấn luyện lại.

    ``run`` tự ghi bảng này; hàm này dành cho engine được lưu trước khi có bảng. Chỉ đọc dữ liệu kiểm định ngoài
    và chấm lại bằng chính engine đó, nên không đổi mô hình, ngưỡng hay bất kỳ số liệu kiểm định nào.
    """
    path = config.engine_path(fast)
    engine = PredictionEngine.load(path)
    _, test = load_splits()
    engine.metadata["peers"] = evaluation.peer_reference(test.X, engine.predict_proba_frame(test.X))
    engine.save(path)
    log(f"Đã gắn bảng so sánh cùng giới, cùng lứa tuổi ({len(engine.metadata['peers']['groups'])} nhóm) -> {path}")
    return engine


def run(fast: bool = False, models: list[str] | None = None, log: Logger = _say) -> PredictionEngine:
    """Huấn luyện toàn bộ và lưu engine. ``fast=True``: mẫu con, không tinh chỉnh - chỉ để chạy thử."""
    dev, test, folds = _load(fast, log)
    keys = models or (["logistic_regression", "lightgbm", *MONOTONE_LADDER] if fast else list(MODEL_SPECS))
    candidates: dict[str, Candidate] = {}
    for key in keys:
        candidates[key] = _candidate(key, dev, test, folds, fast, log, warm=_warm_start(key, dev, fast, candidates))

    base = list(candidates.values())
    trees = [c for c in base if c.key in TREE_MODELS]
    deeps = [c for c in base if c.key in DEEP_MODELS]
    if trees and deeps:
        top = lambda group: max(group, key=lambda c: c.cv.summary()["auc_pr_mean"])  # noqa: E731
        candidates["blend"] = _blend([top(trees), top(deeps)], dev, folds)
    if len(base) >= 3:
        candidates["stack"] = _stack(base, dev, folds)

    selection = select(candidates, dev.y, fast)
    if not fast and models is None:
        first = candidates[selection["chosen"]]
        deeper = _refine(first, dev, test, folds, log)
        if deeper is not None:
            before, after = first.cv.summary()["auc_pr_mean"], deeper.cv.summary()["auc_pr_mean"]
            accepted = after > before
            log(f"Tinh chỉnh sâu: AUC-PR kiểm định chéo {before:.4f} -> {after:.4f} "
                f"({'nhận bộ tham số mới' if accepted else 'giữ bộ tham số vòng đầu'})")
            if accepted:   # mô hình được chọn mạnh lên; áp lại luật để các con số trong hồ sơ chọn khớp nhau
                candidates[first.key] = deeper
                selection = select(candidates, dev.y, fast)
            selection["refinement"] = {"model": first.label, "trials": REFINE_TRIALS, "before": float(before),
                                       "after": float(after), "accepted": bool(accepted)}
    final = candidates[selection["chosen"]]
    log(f"Mô hình được chọn: {final.label} ({selection['reason']})")

    # --- Ngưỡng: chọn trên dự đoán ngoài mẫu của dữ liệu phát triển, KHÔNG chạm vào năm 2025 ---
    oof = final.cv.oof
    thresholds = {
        "screening": evaluation.threshold_for_recall(dev.y, oof, config.TARGET_RECALL),
        "high": evaluation.threshold_for_recall(dev.y, oof, config.HIGH_BAND_RECALL),
    }

    # --- Kiểm định ngoài: dữ liệu năm 2025, mở một lần cho mô hình đã chốt ---
    pipeline = joblib.load(CACHE_DIR / _model_file(final))
    test_proba = positive_proba(pipeline, test.X)
    ci = evaluation.bootstrap_ci(test.y, test_proba, n_boot=100 if fast else config.BOOTSTRAP_ROUNDS)
    at_screening = evaluation.threshold_metrics(test.y, test_proba, thresholds["screening"])
    at_high = evaluation.threshold_metrics(test.y, test_proba, thresholds["high"])
    bands = evaluation.risk_band_table(test.y, test_proba, thresholds["screening"], thresholds["high"])
    calibration = evaluation.calibration_table(test.y, test_proba)
    gains = evaluation.gains_table(test.y, test_proba)
    curve = evaluation.decision_curve(test.y, test_proba)
    subgroups = _subgroups(test, test_proba, thresholds["screening"])
    cv_by_year = evaluation.subgroup_metrics(dev.y, oof, dev.year, thresholds["screening"])

    table = pd.DataFrame([c.row(test.y) for c in candidates.values()]).set_index("key")
    table = table.sort_values("cv_auc_pr_mean", ascending=False)

    dev_proba = positive_proba(pipeline, dev.X)
    engine = PredictionEngine(
        pipeline=pipeline,
        metadata={},
        thresholds=thresholds,
        background=_background(dev.X, dev_proba),
        reference_proba=np.quantile(test_proba, np.linspace(0, 1, 10_001)),
        band_rates=bands["observed_rate"].to_dict(),
    )
    engine.metadata = {
        "package_version": __version__,
        "trained_on": date.today().isoformat(),
        "fast": fast,
        "model_key": final.key,
        "model_label": final.label,
        "params": {**MODEL_SPECS[final.key].defaults, **final.params},
        "tuned": final.tuned,
        "monotone": list(MONOTONE_LADDER.get(final.key, ())),
        "strategy": "none",
        "calibrated": False,
        "features": FEATURE_NAMES,
        "data_source": "CDC SMART BRFSS 2019-2025 (hồ sơ cá nhân) + EPA AQS 2016-2024 (môi trường)",
        "dev_years": list(config.DEV_YEARS),
        "test_year": config.TEST_YEAR,
        "n_train": int(len(dev)),
        "n_test": int(len(test)),
        "train_strokes": int(dev.y.sum()),
        "test_strokes": int(test.y.sum()),
        "n_areas_train": int(len(set(dev.groups))),
        "n_areas_test": int(len(set(test.groups))),
        "prevalence": float(dev.y.mean()),
        "test_prevalence": float(test.y.mean()),
        "target_recall": config.TARGET_RECALL,
        "cv": final.cv.summary(),
        "cv_folds": final.cv.folds.to_dict(orient="records"),
        "cv_at_screening": evaluation.threshold_metrics(dev.y, oof, thresholds["screening"]),
        "cv_calibration": evaluation.calibration_summary(dev.y, oof),
        "test": {metric: row.to_dict() for metric, row in ci.iterrows()},
        "test_at_screening": at_screening,
        "test_at_high": at_high,
        "test_by_age": evaluation.age_group_metrics(test.y, test_proba, test.X["age"], thresholds["screening"]),
        "age_audit": evaluation.age_direction_audit(lambda frame: positive_proba(pipeline, frame), test.X,
                                                     thresholds["screening"], thresholds["high"]),
        "peers": evaluation.peer_reference(test.X, test_proba),
        "test_mean_predicted": float(test_proba.mean()),
        "test_calibration": evaluation.calibration_summary(test.y, test_proba),
        "bands": bands.reset_index().to_dict(orient="records"),
        "gains": gains.reset_index().to_dict(orient="records"),
        "comparison": table.reset_index().to_dict(orient="records"),
        "selection": selection,
        "explanation_method": engine.explainer.method,
        "sklearn_version": sklearn.__version__,
        "dataset_flow": _read_json(config.TABLES_DIR / "dataset_flow.json"),
    }
    engine_file = engine.save(config.engine_path(fast))
    log(f"Đã lưu engine -> {engine_file} (giải thích bằng {engine.explainer.method})")

    # --- Bảng ---
    tables, figures = config.TABLES_DIR, config.FIGURES_DIR
    table.to_csv(tables / "model_comparison.csv")
    ci.to_csv(tables / "final_model_test_metrics.csv")
    bands.to_csv(tables / "risk_bands_test.csv")
    calibration.to_csv(tables / "calibration_test.csv")
    gains.to_csv(tables / "gains_test.csv")
    curve.to_csv(tables / "decision_curve_test.csv", index=False)
    subgroups.to_csv(tables / "subgroups_test.csv")
    cv_by_year.to_csv(tables / "cv_by_survey_year.csv")
    pd.concat({c.label: c.cv.folds.set_index("fold") for c in candidates.values()}, names=["model"]).to_csv(
        tables / "cv_folds.csv")
    _write_json(tables / "best_params.json", {k: {**MODEL_SPECS[k].defaults, **c.params} if k in MODEL_SPECS
                                              else c.params for k, c in candidates.items()})
    _write_json(tables / "selection.json", selection)
    _write_json(tables / "thresholds.json", {
        "thresholds": thresholds, "cv_at_screening": engine.metadata["cv_at_screening"],
        "test_at_screening": at_screening, "test_at_high": at_high,
        "cv_calibration": engine.metadata["cv_calibration"], "test_calibration": engine.metadata["test_calibration"],
    })
    deep_history = {k: c.extra for k, c in candidates.items() if c.extra}
    if deep_history:
        _write_json(tables / "deep_learning_history.json", deep_history)

    # --- Hình ---
    labels = {c.label: (test.y, c.test_proba) for c in candidates.values()}
    baseline = candidates.get(BASELINE_MODEL, final).label
    evaluation.plot_model_comparison(table, final.label, figures / "07_model_comparison.png")
    evaluation.plot_pr_curves(labels, final.label, baseline, figures / "08_pr_curves.png")
    evaluation.plot_roc_curves(labels, final.label, baseline, figures / "09_roc_curves.png")
    evaluation.plot_calibration(test.y, test_proba, figures / "10_calibration.png",
                                f"Hiệu chuẩn của {final.label} trên dữ liệu năm 2025")
    evaluation.plot_threshold_tradeoff(dev.y, oof, thresholds["screening"], figures / "11_threshold_tradeoff.png")
    evaluation.plot_confusion(at_screening, figures / "12_confusion_matrix.png")
    evaluation.plot_gains(gains, figures / "13_gains.png")
    evaluation.plot_decision_curve(curve, thresholds["screening"], figures / "14_decision_curve.png")
    evaluation.plot_subgroups(subgroups, float(ci.loc["roc_auc", "estimate"]), figures / "15_subgroups.png",
                              "Khả năng phân biệt theo nhóm (dữ liệu năm 2025)")
    write_model_card(engine)
    test_row = engine.metadata["test"]
    log(f"Kiểm định ngoài 2025: AUC-PR {test_row['auc_pr']['estimate']:.4f}, ROC-AUC {test_row['roc_auc']['estimate']:.4f}; "
        f"tại ngưỡng sàng lọc recall {at_screening['recall']:.3f}, precision {at_screening['precision']:.3f}")
    return engine


AGE_BANDS = [(18, 44, "18-44 tuổi"), (45, 54, "45-54 tuổi"), (55, 64, "55-64 tuổi"), (65, 74, "65-74 tuổi"),
             (75, 200, "Từ 75 tuổi")]


def _subgroups(test: Split, proba: np.ndarray, threshold: float) -> pd.DataFrame:
    """Kiểm tra công bằng: mô hình có phân biệt và hiệu chuẩn tốt như nhau ở mọi nhóm không.

    Chủng tộc *không* là đặc trưng của mô hình; cột ``x_race`` chỉ được dùng ở đây để soi kết quả.
    """
    age = test.X["age"].to_numpy()
    parts = {
        "Tuổi": pd.Series(np.select([(age >= lo) & (age <= hi) for lo, hi, _ in AGE_BANDS],
                                    [label for *_, label in AGE_BANDS], default="Khác")),
        "Giới": test.X["gender"].map({"Male": "Nam", "Female": "Nữ"}),
    }
    if "x_race" in test.extra:
        parts["Chủng tộc"] = test.extra["x_race"].fillna("Không rõ").astype(str)
    frames = []
    for name, labels in parts.items():
        block = evaluation.subgroup_metrics(test.y, proba, labels.to_numpy(), threshold)
        block.insert(0, "dimension", name)
        frames.append(block)
    return pd.concat(frames)


def _read_json(path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_json(path, payload) -> None:
    def default(value):
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            return float(value)
        if isinstance(value, np.ndarray):
            return value.tolist()
        return str(value)

    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=default), encoding="utf-8")


# --- Model card ------------------------------------------------------------------
def _ci(row: dict[str, float], digits: int = 3) -> str:
    return (f"{vi_number(row['estimate'], digits)} ({vi_number(row['ci_lower'], digits)}"
            f"–{vi_number(row['ci_upper'], digits)})")


def write_model_card(engine: PredictionEngine) -> None:
    """Viết ``reports/model_card.md`` từ metadata của engine - không con số nào gõ tay."""
    m = engine.metadata
    at, hi, cal, cvcal = m["test_at_screening"], m["test_at_high"], m["test_calibration"], m["cv_calibration"]
    sel = m["selection"]
    lines = [
        "# Model card - Stroke Risk Explainer 2.0",
        "",
        f"*Sinh tự động ngày {m['trained_on']} bởi `stroke_advisor.training`"
        + (" - **CHẾ ĐỘ CHẠY THỬ (mẫu con, không tinh chỉnh)**" if m.get("fast") else "") + ".*",
        "",
        "## 1. Mô hình và dữ liệu",
        "",
        f"- Mô hình triển khai: **{m['model_label']}** - {sel['reason']}.",
        f"- Dữ liệu: {m['data_source']}.",
        f"- Phát triển: khảo sát {', '.join(map(str, m['dev_years']))} - {vi_number(m['n_train'], 0)} người trưởng thành, "
        f"{vi_number(m['train_strokes'], 0)} ca từng đột quỵ ({pct(m['prevalence'])}), {m['n_areas_train']} vùng đô thị.",
        f"- Kiểm định ngoài: khảo sát {m['test_year']} - {vi_number(m['n_test'], 0)} người, "
        f"{vi_number(m['test_strokes'], 0)} ca ({pct(m['test_prevalence'])}), {m['n_areas_test']} vùng đô thị. "
        "Năm này không tham gia bất kỳ bước nào của việc huấn luyện, tinh chỉnh, chọn mô hình hay chọn ngưỡng.",
        f"- {len(m['features'])} đặc trưng: " + ", ".join(FEATURES[name].label.lower() for name in m["features"]) + ".",
        "",
        "## 2. So sánh mô hình",
        "",
        "Kiểm định chéo chia fold theo vùng đô thị (mỗi fold chấm trên các vùng mô hình chưa từng thấy). Cột 2025 chỉ để"
        " đối chiếu - việc chọn mô hình hoàn toàn dựa trên cột kiểm định chéo.",
        "",
        "| Mô hình | Họ | AUC-PR (CV) | ROC-AUC (CV) | Brier (CV) | AUC-PR (2025) | ROC-AUC (2025) |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in m["comparison"]:
        mark = " **(được chọn)**" if row["key"] == m["model_key"] else ""
        lines.append(
            f"| {row['model']}{mark} | {row['family']} | {vi_number(row['cv_auc_pr_mean'], 4)} ± "
            f"{vi_number(row['cv_auc_pr_std'], 4)} | {vi_number(row['cv_roc_auc_mean'], 4)} | "
            f"{vi_number(row['cv_brier_mean'], 5)} | {vi_number(row['test_auc_pr'], 4)} | {vi_number(row['test_roc_auc'], 4)} |")
    if sel.get("ladder"):
        lines += [
            "",
            "**Bậc thang ràng buộc đơn điệu.** Mô hình cây tốt nhất theo kiểm định chéo là "
            f"{next(row['model'] for row in m['comparison'] if row['key'] == sel['best_tree'])}. Mức ràng buộc chặt nhất "
            f"còn nằm trong dung sai {vi_number(sel['tolerance'], 3)} AUC-PR được ưu tiên:",
            "",
            "| Mức ràng buộc | Số yếu tố bị cấm học ngược | Kém mô hình cây tốt nhất (AUC-PR) | Trong dung sai |",
            "|---|---|---|---|",
        ]
        for step in sel["ladder"]:
            lines.append(f"| {step['label']} | {step['features']} | {vi_number(step['gap'], 4)} | "
                         f"{'Có' if step['within'] else 'Không'} |")
        lines += ["", f"*Ghi chú về luật chọn:* {sel['amendment']}"]
    if sel.get("refinement"):
        r = sel["refinement"]
        lines += [
            "",
            f"**Tinh chỉnh sâu.** Sau khi chọn, riêng {r['model']} được tinh chỉnh thêm {r['trials']} phép thử Optuna "
            f"(khởi động từ bộ tham số tốt nhất vòng đầu, cùng các fold theo vùng). AUC-PR kiểm định chéo "
            f"{vi_number(r['before'], 4)} -> {vi_number(r['after'], 4)}: "
            + ("nhận bộ tham số mới." if r["accepted"] else "không cải thiện nên giữ bộ tham số vòng đầu."),
        ]
    audit = m.get("age_audit") or {}
    if audit:
        top = next(group for group in audit["groups"] if group["band"] == "high")
        lines += [
            "",
            f"**Soi hướng tuổi.** Lấy {vi_number(audit['n'], 0)} hồ sơ năm {m['test_year']} (những hồ sơ mà thêm "
            f"{audit['step']} tuổi vẫn không quá {audit['cap']}), giữ nguyên mọi mục khác và thêm {audit['step']} tuổi: "
            f"**{vi_number(audit['fell'], 0)} hồ sơ ({pct(audit['fell_share'])})** có con số giảm, trong đó "
            f"{vi_number(top['fell'], 0)} hồ sơ thuộc nhóm Cao; **{vi_number(audit['band_down'], 0)} hồ sơ "
            f"({pct(audit['band_down_share'], 3)})** tụt xuống nhóm thấp hơn. Mức giảm trung vị "
            f"{vi_number(audit['median_drop'] * 100, 2)} điểm phần trăm, lớn nhất "
            f"{vi_number(audit['largest_drop'] * 100, 1)} điểm phần trăm.",
        ]
        if audit["fell"]:
            lines += [
                "",
                "Con số giảm khi tuổi tăng xuất hiện ở hồ sơ có nhiều bệnh nền nặng: trong dữ liệu khảo sát, người "
                "trẻ khai rất nhiều bệnh nền có tỉ lệ từng đột quỵ cao hơn người lớn tuổi khai như vậy. Mức ràng buộc "
                "theo tuổi đã được thử trong bậc thang ở trên. Hệ quả thực tế: thứ tự giữa những người cùng ở nhóm Cao "
                "có thể không theo tuổi; việc ai thuộc nhóm nào gần như không đổi.",
            ]
    if sel.get("challenger"):
        d = sel["challenger_delta"]["auc_pr"]
        lines += [
            "",
            f"Đối chứng mạnh nhất ngoài họ cây là **{sel['challenger_label']}**: chênh AUC-PR so với mô hình được chọn "
            f"{vi_number(d['delta'], 4)} (khoảng tin cậy 95%: {vi_number(d['ci_lower'], 4)} đến {vi_number(d['ci_upper'], 4)}). "
            + ("Vượt ngưỡng 0,005 đã ấn định - còn dư địa cho bản sau." if sel["headroom"]
               else "Chưa đạt ngưỡng 0,005 đã ấn định trước, nên độ phức tạp thêm vào không đáng đổi lấy việc mất "
                    "lời giải thích TreeSHAP chính xác."),
        ]
    lines += [
        "",
        "## 3. Kết quả kiểm định ngoài (năm 2025)",
        "",
        "| Thước đo | Giá trị (khoảng tin cậy 95%) |",
        "|---|---|",
        f"| AUC-PR | {_ci(m['test']['auc_pr'])} - gấp "
        f"{vi_number(m['test']['auc_pr']['estimate'] / m['test_prevalence'], 1)} lần đoán ngẫu nhiên |",
        f"| ROC-AUC | {_ci(m['test']['roc_auc'])} |",
        f"| Brier | {_ci(m['test']['brier'], 4)} |",
        "",
        f"Tại ngưỡng sàng lọc **{pct(at['threshold'])}** (chọn trên dữ liệu phát triển để bắt 80% số ca): bắt được "
        f"**{pct(at['recall'])}** số ca ({vi_number(at['tp'], 0)}/{vi_number(at['tp'] + at['fn'], 0)}), cần mời "
        f"{pct(at['flagged_share'])} số người, precision {pct(at['precision'])}, specificity {pct(at['specificity'])}.",
        f"Tại ngưỡng nhóm cao **{pct(hi['threshold'])}**: {pct(hi['flagged_share'])} số người chứa {pct(hi['recall'])} "
        f"số ca, precision {pct(hi['precision'])}.",
        "",
        "| Nhóm nguy cơ | Tỉ lệ người | Tỉ lệ đột quỵ quan sát | Phần số ca rơi vào nhóm |",
        "|---|---|---|---|",
    ]
    names = {"low": "Thấp", "moderate": "Cần lưu ý", "high": "Cao"}
    for band in m["bands"]:
        lines.append(f"| {names[band['band']]} | {pct(band['share_of_people'])} | {pct(band['observed_rate'])} | "
                     f"{pct(band['share_of_strokes'])} |")
    top = {round(g["share_of_people"], 1): g for g in m["gains"]}
    lines += [
        "",
        f"Ưu tiên theo mô hình: 10% người nguy cơ cao nhất chứa {pct(top[0.1]['cumulative_share_of_strokes'])} số ca "
        f"(lift {vi_number(top[0.1]['cumulative_lift'], 1)}×); 20% chứa {pct(top[0.2]['cumulative_share_of_strokes'])}; "
        f"30% chứa {pct(top[0.3]['cumulative_share_of_strokes'])}.",
        "",
        "## 4. Hiệu chuẩn xác suất",
        "",
        "| | Dự đoán trung bình | Tỉ lệ quan sát | Quan sát/Kỳ vọng | Hệ số góc | ECE |",
        "|---|---|---|---|---|---|",
        f"| Kiểm định chéo 2019-2023 | {pct(cvcal['mean_predicted'], 2)} | {pct(cvcal['observed_rate'], 2)} | "
        f"{vi_number(cvcal['observed_expected'], 3)} | {vi_number(cvcal['slope'], 3)} | {vi_number(cvcal['ece'], 4)} |",
        f"| Kiểm định ngoài 2025 | {pct(cal['mean_predicted'], 2)} | {pct(cal['observed_rate'], 2)} | "
        f"{vi_number(cal['observed_expected'], 3)} | {vi_number(cal['slope'], 3)} | {vi_number(cal['ece'], 4)} |",
        "",
        "Mô hình học trên phân bố thật (không lấy mẫu lại, không trọng số lớp) nên xác suất không cần hiệu chuẩn thêm.",
        "",
        "## 5. Giới hạn cần biết",
        "",
        "- Nhãn là *đã từng được chẩn đoán đột quỵ* (tự khai), không phải *sẽ đột quỵ trong N năm tới*: mô hình xếp hạng mức"
        " độ giống với người đã từng đột quỵ, dùng để ưu tiên khám tầm soát, không dùng để chẩn đoán.",
        "- Dữ liệu là người trưởng thành sống ở các vùng đô thị Hoa Kỳ. Dùng cho quần thể khác (ví dụ Việt Nam) cần kiểm"
        " định lại; nồng độ bụi mịn ở nhiều thành phố châu Á nằm ngoài khoảng mô hình đã thấy và ứng dụng sẽ cảnh báo.",
        "- Yếu tố môi trường đo ở cấp vùng đô thị (trung bình 3 năm trước khảo sát), không phải phơi nhiễm cá nhân.",
        "- Mô hình không dùng thu nhập, học vấn, chủng tộc, thuốc đang dùng hay các biến là *hậu quả* của đột quỵ (sức khỏe"
        " tự đánh giá, khó đi lại, tình trạng việc làm) - xem phân tích độ nhạy trong `reports/sensitivity_report.md`.",
        "",
    ]
    (config.REPORTS_DIR / "model_card.md").write_text("\n".join(lines), encoding="utf-8")
