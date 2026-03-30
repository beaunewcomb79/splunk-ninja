"""LSTM temporal pattern modelling.

Trains an LSTM to predict the next value in a sequence and uses prediction
error to detect temporal drift or unexpected patterns.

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
# Internal LSTM model
# ---------------------------------------------------------------------------

class _SequencePredictor(nn.Module if AVAILABLE else object):  # type: ignore[misc]
    """Single-layer LSTM that predicts the next scalar value."""

    def __init__(self, input_dim: int, hidden_dim: int) -> None:
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, batch_first=True)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, x: Any) -> Any:
        out, _ = self.lstm(x)
        # Take the output at the last time step
        last = out[:, -1, :]
        return self.fc(last)


# ---------------------------------------------------------------------------
# Train
# ---------------------------------------------------------------------------

def train_sequence_model(
    sequences: np.ndarray,
    hidden_dim: int = 32,
    epochs: int = 30,
    learning_rate: float = 0.001,
) -> dict:
    """Train an LSTM to predict the next value in a sequence.

    The input is treated as overlapping windows where the last value of
    each window is the target and the preceding values are features.

    Args:
        sequences: 2-D array of shape (n_sequences, seq_length).
            Each row is one window of sequential values.  If a 1-D array
            is provided it is treated as a single time series and sliced
            into overlapping windows of length ``min(len, 10)``.
        hidden_dim: Number of LSTM hidden units.
        epochs: Number of training epochs.
        learning_rate: Adam optimizer learning rate.

    Returns:
        {
            "model_state": bytes,
            "train_loss": float,
            "hidden_dim": int,
            "seq_length": int,
        }

    Raises:
        ImportError: If torch is not installed.
        ValueError: If data is too short to form sequences.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    sequences = np.asarray(sequences, dtype=np.float32)

    # Auto-window a 1-D time series
    if sequences.ndim == 1:
        win = min(10, len(sequences) - 1)
        if win < 2:
            raise ValueError("Time series must have at least 3 values.")
        windows = []
        for i in range(len(sequences) - win):
            windows.append(sequences[i : i + win + 1])
        sequences = np.array(windows, dtype=np.float32)

    if sequences.shape[0] == 0 or sequences.shape[1] < 2:
        raise ValueError("Need at least one sequence of length >= 2.")

    # Split into input (all but last) and target (last value)
    x_np = sequences[:, :-1]
    y_np = sequences[:, -1:]

    seq_length = x_np.shape[1]

    # Reshape x to (batch, seq_length, 1) for LSTM
    x_tensor = torch.from_numpy(x_np).unsqueeze(-1)
    y_tensor = torch.from_numpy(y_np)

    model = _SequencePredictor(input_dim=1, hidden_dim=hidden_dim)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    criterion = nn.MSELoss()

    model.train()
    final_loss = float("nan")
    for _epoch in range(epochs):
        optimizer.zero_grad()
        pred = model(x_tensor)
        loss = criterion(pred, y_tensor)
        loss.backward()
        optimizer.step()
        final_loss = loss.item()

    buf = io.BytesIO()
    torch.save(model.state_dict(), buf)
    model_bytes = buf.getvalue()

    return {
        "model_state": model_bytes,
        "train_loss": float(final_loss),
        "hidden_dim": hidden_dim,
        "seq_length": seq_length,
    }


# ---------------------------------------------------------------------------
# Detect sequence drift
# ---------------------------------------------------------------------------

def detect_sequence_drift(
    sequences: np.ndarray,
    model_state: bytes,
    hidden_dim: int = 32,
    threshold_percentile: float = 95.0,
) -> dict:
    """Use a trained LSTM to find unexpected sequences.

    Args:
        sequences: 2-D array of shape (n_sequences, seq_length + 1).
            The last column is the actual next value.  1-D arrays are
            windowed automatically (same logic as training).
        model_state: Serialised state dict from :func:`train_sequence_model`.
        hidden_dim: Must match the value used during training.
        threshold_percentile: Percentile above which prediction error
            is flagged as anomalous (0-100).

    Returns:
        {
            "prediction_errors": np.ndarray,
            "anomaly_indices": list[int],
            "threshold": float,
        }

    Raises:
        ImportError: If torch is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    sequences = np.asarray(sequences, dtype=np.float32)

    # Auto-window a 1-D time series
    if sequences.ndim == 1:
        win = min(10, len(sequences) - 1)
        if win < 2:
            return {
                "prediction_errors": np.array([], dtype=np.float32),
                "anomaly_indices": [],
                "threshold": 0.0,
            }
        windows = []
        for i in range(len(sequences) - win):
            windows.append(sequences[i : i + win + 1])
        sequences = np.array(windows, dtype=np.float32)

    if sequences.shape[0] == 0 or sequences.shape[1] < 2:
        return {
            "prediction_errors": np.array([], dtype=np.float32),
            "anomaly_indices": [],
            "threshold": 0.0,
        }

    x_np = sequences[:, :-1]
    y_np = sequences[:, -1]
    seq_length = x_np.shape[1]

    x_tensor = torch.from_numpy(x_np).unsqueeze(-1)

    model = _SequencePredictor(input_dim=1, hidden_dim=hidden_dim)
    buf = io.BytesIO(model_state)
    state_dict = torch.load(buf, weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()

    with torch.no_grad():
        predictions = model(x_tensor).squeeze(-1).numpy()

    errors = np.abs(predictions - y_np)
    threshold = float(np.percentile(errors, threshold_percentile))
    anomaly_indices = np.where(errors > threshold)[0].tolist()

    return {
        "prediction_errors": errors,
        "anomaly_indices": anomaly_indices,
        "threshold": threshold,
    }
