"""Centralized quality & acceptance gate thresholds across all FloodWatch modules.

This module defines the canonical threshold values in :class:`GateThresholds` (exposed via
the module-level :data:`GATES` singleton) together with helper predicates that evaluate
stage metric dictionaries into ``{gate_name: passed}`` boolean mappings.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GateThresholds:
    """Default acceptance thresholds across all FloodWatch pipeline stages.

    Attributes:
        detector_map50: Minimum ``mAP@0.50`` required for the object detector.
        presence_f1: Minimum macro-averaged F1 score for flood-presence classification.
        presence_specificity: Target specificity for flood-presence classification (defined
            here as a reference threshold; not currently checked by :func:`presence_gates`).
        water_iou_general: Minimum water-class IoU on general-domain imagery.
        water_iou_cctv: Minimum water-class IoU on CCTV-domain imagery.
        g2_within1: Minimum within-1-band ordinal accuracy for car-submergence G2 grading.
        g2_undercall2_max: Maximum allowed severe under-call rate (under-predicting by ``>= 2``
            ordinal bands) for car-submergence G2 grading.
        g2_recall_b4: Minimum recall on the deepest submergence band ``"B4 (>85 cm)"``.
        cctv_mae_cm: Maximum out-of-fold Mean Absolute Error (in cm) for CCTV depth
            calibration.
        cctv_coverage_lo: Lower bound of acceptable prediction-interval coverage in CCTV
            calibration.
        cctv_coverage_hi: Upper bound of acceptable prediction-interval coverage in CCTV
            calibration.
        temporal_flicker_reduction: Minimum relative flicker reduction expected from temporal
            smoothing.
        temporal_peak_error_cm: Maximum allowed peak depth error (in cm) after temporal
            smoothing.
        event_latency_max_s: Maximum allowed flood-event detection latency (in seconds).
    """

    detector_map50: float = 0.55
    presence_f1: float = 0.85
    presence_specificity: float = 0.90
    water_iou_general: float = 0.70
    water_iou_cctv: float = 0.75
    g2_within1: float = 0.85
    g2_undercall2_max: float = 0.10
    g2_recall_b4: float = 0.60
    cctv_mae_cm: float = 3.0
    cctv_coverage_lo: float = 0.75
    cctv_coverage_hi: float = 0.85
    temporal_flicker_reduction: float = 0.50
    temporal_peak_error_cm: float = 10.0
    event_latency_max_s: float = 30.0


GATES = GateThresholds()


def detector_gates(test_metrics: dict) -> dict[str, bool]:
    """Evaluate object-detector acceptance gates on test metrics.

    Args:
        test_metrics: Evaluation mapping containing a numeric ``"mAP50"`` entry.

    Returns:
        Mapping ``{"mAP50_ge_0.55": bool}`` indicating whether ``mAP50 >= GATES.detector_map50``.

    Raises:
        KeyError: If ``"mAP50"`` is missing from ``test_metrics``.
        TypeError, ValueError: If ``test_metrics["mAP50"]`` cannot be converted to ``float``.
    """
    return {"mAP50_ge_0.55": float(test_metrics["mAP50"]) >= GATES.detector_map50}


def presence_gates(test_metrics: dict) -> dict[str, bool]:
    """Evaluate flood-presence classifier acceptance gates on test metrics.

    Note:
        Only ``"macro_f1"`` is evaluated; ``GATES.presence_specificity`` is not checked here.

    Args:
        test_metrics: Evaluation mapping containing a numeric ``"macro_f1"`` entry.

    Returns:
        Mapping ``{"macro_f1_ge_0.85": bool}`` indicating whether
        ``macro_f1 >= GATES.presence_f1``.

    Raises:
        KeyError: If ``"macro_f1"`` is missing from ``test_metrics``.
        TypeError, ValueError: If ``test_metrics["macro_f1"]`` cannot be converted to ``float``.
    """
    return {"macro_f1_ge_0.85": float(test_metrics["macro_f1"]) >= GATES.presence_f1}


def water_gates(overall_metrics: dict, *, cctv: bool = False) -> dict[str, bool]:
    """Evaluate water-segmentation IoU acceptance gate.

    Args:
        overall_metrics: Segmentation metrics mapping containing a numeric ``"water_iou"`` entry.
        cctv: When ``True``, applies the stricter CCTV threshold
            (:attr:`GateThresholds.water_iou_cctv`); otherwise uses
            :attr:`GateThresholds.water_iou_general`.

    Returns:
        Single-entry mapping ``{f"water_iou_ge_{target:.2f}": bool}`` indicating whether
        ``water_iou >= target``.

    Raises:
        KeyError: If ``"water_iou"`` is missing from ``overall_metrics``.
        TypeError, ValueError: If ``overall_metrics["water_iou"]`` cannot be cast to ``float``.
    """
    target = GATES.water_iou_cctv if cctv else GATES.water_iou_general
    key = f"water_iou_ge_{target:.2f}"
    return {key: float(overall_metrics["water_iou"]) >= target}


def submergence_g2_gates(band_summary: dict) -> dict[str, bool]:
    """Evaluate ordinal car-submergence (G2) quality gates across depth bands.

    Args:
        band_summary: Summary dictionary expected to contain:
            - ``"within1"``: Fraction of predictions within 1 ordinal band of ground truth.
            - ``"under_call2"``: Fraction of predictions under-calling by ``>= 2`` bands.
            - ``"recall"`` (optional): Mapping of band label to metrics dict; reads
              ``band_summary["recall"]["B4 (>85 cm)"]["recall"]`` (defaults to ``0.0`` when
              missing or falsy).

    Returns:
        Mapping with three boolean gate flags:
        ``"within1>=0.85"``, ``"under_call2<=0.10"``, and ``"recall_B4>=0.60"``.

    Raises:
        KeyError: If ``"within1"`` or ``"under_call2"`` is missing from ``band_summary``.
        TypeError, ValueError: If any checked metric value cannot be cast to ``float``.
    """
    b4 = (band_summary.get("recall") or {}).get("B4 (>85 cm)") or {}
    return {
        "within1>=0.85": float(band_summary["within1"]) >= GATES.g2_within1,
        "under_call2<=0.10": float(band_summary["under_call2"]) <= GATES.g2_undercall2_max,
        "recall_B4>=0.60": float(b4.get("recall") or 0.0) >= GATES.g2_recall_b4,
    }


def cctv_calibration_gates(oof_metrics: dict) -> dict[str, bool]:
    """Evaluate out-of-fold CCTV water-depth calibration gates.

    Missing or ``None`` values for ``"mae_cm"`` or ``"coverage"`` cause the corresponding
    gate to evaluate to ``False`` rather than raising ``KeyError``.

    Args:
        oof_metrics: Out-of-fold calibration metrics mapping optionally containing
            ``"mae_cm"`` (MAE in centimeters) and ``"coverage"`` (empirical interval coverage
            in ``[0.0, 1.0]``).

    Returns:
        Mapping with boolean flags ``"oof_mae<=3.0"`` and ``"oof_coverage_in_0.75_0.85"``.

    Raises:
        TypeError, ValueError: If a non-``None`` metric value cannot be converted to ``float``.
    """
    mae = oof_metrics.get("mae_cm")
    cov = oof_metrics.get("coverage")
    return {
        "oof_mae<=3.0": mae is not None and float(mae) <= GATES.cctv_mae_cm,
        "oof_coverage_in_0.75_0.85": (
            cov is not None and GATES.cctv_coverage_lo <= float(cov) <= GATES.cctv_coverage_hi
        ),
    }
