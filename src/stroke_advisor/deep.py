"""Mô hình học sâu cho dữ liệu bảng (PyTorch): MLP có embedding và FT-Transformer.

Hai kiến trúc này là "phép thử đối chứng" cho họ boosting: nếu học sâu khai thác được tương tác mà cây bỏ sót,
AUC-PR ngoài mẫu sẽ cho thấy. Cả hai nhận thẳng DataFrame đúng lược đồ và tự mã hoá:

* biến số: điền khuyết bằng trung vị, chuẩn hoá (tham số học từ phần huấn luyện);
* biến phân loại (kể cả nhị phân): chỉ số nguyên -> embedding học được.

FT-Transformer (Gorishniy và cs., NeurIPS 2021): mỗi đặc trưng thành một token ``d`` chiều, thêm token [CLS],
đi qua các khối Transformer (pre-norm); đầu ra đọc từ [CLS].

Huấn luyện: AdamW + lịch one-cycle, hàm mất mát BCE *không* đặt trọng số lớp (để xác suất không bị méo), dừng
sớm theo AUC-PR trên 10% phần huấn luyện được tách riêng, lấy lại trọng số của epoch tốt nhất.
"""

from __future__ import annotations

import copy
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.metrics import average_precision_score

from .schema import BINARY_FEATURES, FEATURES, NOMINAL_FEATURES, NUMERIC_FEATURES

CATEGORICAL = list(BINARY_FEATURES) + list(NOMINAL_FEATURES)
CARDINALITIES = [len(FEATURES[name].values) for name in CATEGORICAL]


def pick_device(min_free_mb: int = 900) -> str:
    """"cuda" nếu có GPU *và* còn đủ bộ nhớ trống (GPU có thể đang bận việc khác), ngược lại "cpu"."""
    import torch

    if not torch.cuda.is_available():
        return "cpu"
    try:
        free, _ = torch.cuda.mem_get_info()
    except Exception:  # noqa: BLE001 - driver cũ không trả được thông tin
        return "cpu"
    return "cuda" if free / 2**20 >= min_free_mb else "cpu"


def _build_network(arch: str, n_numeric: int, cardinalities: list[int], p: dict[str, Any]):
    import torch
    from torch import nn

    class MLP(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.embeddings = nn.ModuleList(nn.Embedding(c, p["d_embedding"]) for c in cardinalities)
            width, layers = n_numeric + p["d_embedding"] * len(cardinalities), []
            for hidden in p["hidden"]:
                layers += [nn.Linear(width, hidden), nn.BatchNorm1d(hidden), nn.SiLU(), nn.Dropout(p["dropout"])]
                width = hidden
            self.body = nn.Sequential(*layers)
            self.head = nn.Linear(width, 1)

        def forward(self, numeric, categorical):
            parts = [numeric] + [emb(categorical[:, i]) for i, emb in enumerate(self.embeddings)]
            return self.head(self.body(torch.cat(parts, dim=1))).squeeze(1)

    class FTTransformer(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            d = p["d_token"]
            self.numeric_weight = nn.Parameter(torch.empty(n_numeric, d))
            self.numeric_bias = nn.Parameter(torch.zeros(n_numeric, d))
            nn.init.normal_(self.numeric_weight, std=d ** -0.5)
            self.embeddings = nn.ModuleList(nn.Embedding(c, d) for c in cardinalities)
            self.cls = nn.Parameter(torch.zeros(1, 1, d))
            nn.init.normal_(self.cls, std=d ** -0.5)
            block = nn.TransformerEncoderLayer(
                d_model=d, nhead=p["n_heads"], dim_feedforward=int(d * p["ffn_factor"]), dropout=p["dropout"],
                activation="gelu", batch_first=True, norm_first=True,
            )
            self.encoder = nn.TransformerEncoder(block, num_layers=p["n_layers"], enable_nested_tensor=False)
            self.head = nn.Sequential(nn.LayerNorm(d), nn.ReLU(), nn.Linear(d, 1))

        def forward(self, numeric, categorical):
            tokens = [numeric.unsqueeze(-1) * self.numeric_weight + self.numeric_bias]
            tokens += [emb(categorical[:, i]).unsqueeze(1) for i, emb in enumerate(self.embeddings)]
            x = torch.cat([self.cls.expand(len(numeric), -1, -1)] + tokens, dim=1)
            return self.head(self.encoder(x)[:, 0]).squeeze(1)

    return MLP() if arch == "mlp" else FTTransformer()


_ARCH_DEFAULTS: dict[str, dict[str, Any]] = {
    "mlp": {"d_embedding": 8, "hidden": (256, 128, 64), "dropout": 0.15,
            "lr": 2e-3, "weight_decay": 1e-5, "batch_size": 2048, "max_epochs": 30, "patience": 5},
    "ft_transformer": {"d_token": 64, "n_heads": 8, "n_layers": 3, "ffn_factor": 4 / 3, "dropout": 0.1,
                       "lr": 1e-3, "weight_decay": 1e-5, "batch_size": 1024, "max_epochs": 20, "patience": 4},
}


class TabularNetClassifier(ClassifierMixin, BaseEstimator):
    """Bộ phân loại PyTorch theo giao diện scikit-learn (``fit`` / ``predict_proba`` trên DataFrame lược đồ)."""

    def __init__(self, arch: str = "mlp", random_state: int = 42, device: str = "auto",
                 max_epochs: int | None = None, max_rows: int | None = None, verbose: bool = False) -> None:
        self.arch = arch
        self.random_state = random_state
        self.device = device
        self.max_epochs = max_epochs
        self.max_rows = max_rows      # giới hạn số hồ sơ huấn luyện (khi buộc phải chạy trên CPU)
        self.verbose = verbose

    # --- Mã hoá ----------------------------------------------------------------
    def _encode(self, X: pd.DataFrame, fit: bool = False) -> tuple[np.ndarray, np.ndarray]:
        numeric = X[NUMERIC_FEATURES].to_numpy(dtype=np.float32)
        if fit:
            self.medians_ = np.nanmedian(numeric, axis=0)
        numeric = np.where(np.isnan(numeric), self.medians_, numeric)
        if fit:
            self.means_, self.scales_ = numeric.mean(axis=0), numeric.std(axis=0) + 1e-6
        numeric = ((numeric - self.means_) / self.scales_).astype(np.float32)
        categorical = np.column_stack([
            X[name].map({value: i for i, value in enumerate(FEATURES[name].values)}).to_numpy(dtype=np.int64)
            for name in CATEGORICAL
        ])
        return numeric, categorical

    # --- Huấn luyện ------------------------------------------------------------
    def fit(self, X: pd.DataFrame, y) -> "TabularNetClassifier":
        import torch

        p = dict(_ARCH_DEFAULTS[self.arch])
        if self.max_epochs:
            p["max_epochs"] = self.max_epochs
        device = pick_device() if self.device == "auto" else self.device
        torch.manual_seed(self.random_state)
        rng = np.random.default_rng(self.random_state)

        y = np.asarray(y, dtype=np.float32)
        order = rng.permutation(len(y))
        if self.max_rows and len(order) > self.max_rows:
            order = order[: self.max_rows]
        n_valid = max(1, int(0.1 * len(order)))
        valid_idx, train_idx = order[:n_valid], order[n_valid:]

        numeric, categorical = self._encode(X, fit=True)
        tensors = {
            "num": torch.from_numpy(numeric).to(device), "cat": torch.from_numpy(categorical).to(device),
            "y": torch.from_numpy(y).to(device),
        }
        train = torch.from_numpy(train_idx).to(device)
        net = _build_network(self.arch, len(NUMERIC_FEATURES), CARDINALITIES, p).to(device)
        optimizer = torch.optim.AdamW(net.parameters(), lr=p["lr"], weight_decay=p["weight_decay"])
        steps = int(np.ceil(len(train) / p["batch_size"]))
        scheduler = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=p["lr"], total_steps=steps * p["max_epochs"],
                                                        pct_start=0.15)
        loss_fn = torch.nn.BCEWithLogitsLoss()
        amp = device == "cuda"
        scaler = torch.amp.GradScaler(enabled=amp)
        generator = torch.Generator(device=device).manual_seed(self.random_state)

        best_score, best_state, stale = -np.inf, None, 0
        self.history_: list[dict[str, float]] = []
        for epoch in range(p["max_epochs"]):
            net.train()
            shuffled = train[torch.randperm(len(train), device=device, generator=generator)]
            for start in range(0, len(shuffled), p["batch_size"]):
                batch = shuffled[start:start + p["batch_size"]]
                with torch.autocast(device_type=device, enabled=amp):
                    loss = loss_fn(net(tensors["num"][batch], tensors["cat"][batch]).float(), tensors["y"][batch])
                optimizer.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
            score = float(average_precision_score(
                y[valid_idx], self._forward(net, numeric[valid_idx], categorical[valid_idx], device)))
            self.history_.append({"epoch": epoch + 1, "valid_auc_pr": score})
            if self.verbose:
                print(f"      epoch {epoch + 1}: AUC-PR kiểm định {score:.4f}", flush=True)
            if score > best_score + 1e-5:
                best_score, stale = score, 0
                best_state = copy.deepcopy({k: v.detach().cpu() for k, v in net.state_dict().items()})
            else:
                stale += 1
                if stale >= p["patience"]:
                    break
        net.load_state_dict(best_state)
        self.net_ = net.cpu().eval()        # lưu trên CPU để tệp mô hình nạp được ở máy không có GPU
        self.params_ = p
        self.device_ = device
        self.best_epoch_ = int(np.argmax([h["valid_auc_pr"] for h in self.history_]) + 1)
        self.classes_ = np.array([0, 1])
        del tensors
        if device == "cuda":
            torch.cuda.empty_cache()
        return self

    # --- Lưu / nạp -------------------------------------------------------------
    def __getstate__(self) -> dict[str, Any]:
        """Lưu trọng số dưới dạng mảng NumPy thay cho đối tượng mạng.

        Lớp mạng được dựng bên trong ``_build_network`` nên pickle không tìm lại được nó; lưu trọng số còn giúp
        tệp mô hình không phụ thuộc phiên bản PyTorch. Khi nạp, mạng được dựng lại từ ``arch`` và ``params_``.
        """
        state = dict(self.__dict__)
        net = state.pop("net_", None)
        if net is not None:
            state["weights_"] = {name: tensor.detach().cpu().numpy() for name, tensor in net.state_dict().items()}
        return state

    def __setstate__(self, state: dict[str, Any]) -> None:
        state = dict(state)
        weights = state.pop("weights_", None)
        self.__dict__.update(state)
        if weights is not None:
            import torch

            net = _build_network(self.arch, len(NUMERIC_FEATURES), CARDINALITIES, self.params_)
            net.load_state_dict({name: torch.from_numpy(np.array(value)) for name, value in weights.items()})
            self.net_ = net.eval()

    # --- Dự đoán ---------------------------------------------------------------
    @staticmethod
    def _forward(net, numeric: np.ndarray, categorical: np.ndarray, device: str, batch: int = 16384) -> np.ndarray:
        import torch

        net.eval()
        out = []
        with torch.no_grad():
            for start in range(0, len(numeric), batch):
                num = torch.from_numpy(numeric[start:start + batch]).to(device)
                cat = torch.from_numpy(categorical[start:start + batch]).to(device)
                with torch.autocast(device_type=device, enabled=device == "cuda"):
                    out.append(torch.sigmoid(net(num, cat).float()).cpu().numpy())
        return np.concatenate(out)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        numeric, categorical = self._encode(X)
        device = "cpu" if len(X) < 50_000 else pick_device()
        net = self.net_.to(device)
        positive = self._forward(net, numeric, categorical, device)
        self.net_ = net.cpu()
        return np.column_stack([1 - positive, positive])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)
