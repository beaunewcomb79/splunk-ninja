"""Reconstruction-error anomaly detection using autoencoders.

Trains a simple symmetric autoencoder on "normal" data and flags
observations with high reconstruction error as anomalies.

Requires: torch (optional).  Install with: pip install ninja-ml[deep]
"""

from __future__ import annotations

import io
from typing import Any

import numpy as np

try:
    import torch
    import torch.nn as nn

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_INSTALL_HINT = (
    "This function requires PyTorch. Install with: pip install ninja-ml[deep]"
)


# ---------------------------------------------------------------------------
# Internal model definition (only used when torch is present)
# ---------------------------------------------------------------------------

def _build_autoencoder(input_dim: int, encoding_dim: int) -> Any:
    """Return a simple symmetric autoencoder as an nn.Sequential."""
    model = nn.Sequential(
        nn.Linear(input_dim, encoding_dim),
        nn.ReLU(),
        nn.Linear(encoding_dim, input_dim),
    )
    return model


# ---------------------------------------------------------------------------
# Train
# ---------------------------------------------------------------------------

def train_autoencoder(
    data: np.ndarray,
    encoding_dim: int = 8,
    epochs: int = 50,
    learning_rate: float = 0.001,
) -> dict:
    """Build and train a simple autoencoder on *normal* data.

    Architecture: input -> encoding_dim (ReLU) -> input (symmetric).

    Args:
        data: 2-D array of shape (n_samples, n_features).
              1-D arrays are reshaped to (n, 1).
        encoding_dim: Size of the bottleneck layer.
        epochs: Number of training epochs.
        learning_rate: Adam optimizer learning rate.

    Returns:
        {
            "model_state": bytes,   # serialised model state dict
            "train_loss": float,    # final epoch MSE loss
            "encoding_dim": int,
            "input_dim": int,
        }

    Raises:
        ImportError: If torch is not installed.
        ValueError: If data is empty.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    data = np.asarray(data, dtype=np.float32)
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    if data.shape[0] == 0:
        raise ValueError("data must contain at least one sample.")

    # Remove rows with NaN
    valid_mask = ~np.isnan(data).any(axis=1)
    data = data[valid_mask]
    if data.shape[0] == 0:
        raise ValueError("All rows contain NaN values.")

    input_dim = data.shape[1]
    effective_encoding = min(encoding_dim, input_dim)

    tensor = torch.from_numpy(data)
    model = _build_autoencoder(input_dim, effective_encoding)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    criterion = nn.MSELoss()

    model.train()
    final_loss = float("nan")
    for _epoch in range(epochs):
        optimizer.zero_grad()
        reconstructed = model(tensor)
        loss = criterion(reconstructed, tensor)
        loss.backward()
        optimizer.step()
        final_loss = loss.item()

    # Serialise model state
    buf = io.BytesIO()
    torch.save(model.state_dict(), buf)
    model_bytes = buf.getvalue()

    return {
        "model_state": model_bytes,
        "train_loss": float(final_loss),
        "encoding_dim": effective_encoding,
        "input_dim": input_dim,
    }


# ---------------------------------------------------------------------------
# Detect
# ---------------------------------------------------------------------------

def detect_with_autoencoder(
    data: np.ndarray,
    model_state: bytes,
    input_dim: int,
    encoding_dim: int = 8,
    threshold_percentile: float = 95.0,
) -> dict:
    """Compute reconstruction errors and flag anomalies.

    Args:
        data: 2-D array of shape (n_samples, input_dim).
              1-D arrays are reshaped to (n, 1).
        model_state: Serialised state dict from :func:`train_autoencoder`.
        input_dim: Number of input features the model was trained on.
        encoding_dim: Bottleneck size used during training.
        threshold_percentile: Percentile of reconstruction error above
            which a sample is considered anomalous (0-100).

    Returns:
        {
            "reconstruction_errors": np.ndarray,
            "threshold": float,
            "anomaly_indices": list[int],
            "anomaly_scores": np.ndarray,
        }

    Raises:
        ImportError: If torch is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    data = np.asarray(data, dtype=np.float32)
    if data.ndim == 1:
        data = data.reshape(-1, 1)

    if data.shape[0] == 0:
        return {
            "reconstruction_errors": np.array([], dtype=np.float32),
            "threshold": 0.0,
            "anomaly_indices": [],
            "anomaly_scores": np.array([], dtype=np.float32),
        }

    model = _build_autoencoder(input_dim, encoding_dim)
    buf = io.BytesIO(model_state)
    state_dict = torch.load(buf, weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()

    tensor = torch.from_numpy(data)
    with torch.no_grad():
        reconstructed = model(tensor)

    # Per-sample mean squared error
    errors = ((tensor - reconstructed) ** 2).mean(dim=1).numpy()
    threshold = float(np.percentile(errors, threshold_percentile))
    anomaly_mask = errors > threshold
    anomaly_indices = np.where(anomaly_mask)[0].tolist()

    # Normalise scores to [0, 1] range
    err_max = errors.max()
    if err_max > 0:
        anomaly_scores = errors / err_max
    else:
        anomaly_scores = np.zeros_like(errors)

    return {
        "reconstruction_errors": errors,
        "threshold": threshold,
        "anomaly_indices": anomaly_indices,
        "anomaly_scores": anomaly_scores,
    }
