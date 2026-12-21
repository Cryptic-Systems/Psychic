"""Expose specialist research tests to repository Python CI discovery."""
from specialists.spatial_production.synthetic.test_generator import SyntheticGeneratorTests
from specialists.spatial_production.synthetic.test_benchmark import BenchmarkCatalogTests
from specialists.spatial_production.synthetic.test_dsp_measurements import StereoMeasurementTests
from specialists.spatial_production.synthetic.test_source_references import SourceReferenceTests
from specialists.spatial_production.synthetic.test_source_diagnostics import SourceDiagnosticsTests
from specialists.spatial_production.synthetic.test_temporal_diagnostics import TemporalDiagnosticsTests
from specialists.spatial_production.synthetic.test_frequency_dependent_pan import FrequencyDependentPanTests
from specialists.spatial_production.synthetic.test_parameter_sweep import ParameterSweepTests
from specialists.spatial_production.synthetic.test_feature_extraction import FeatureExtractionTests
from specialists.spatial_production.synthetic.test_measurement_quality import MeasurementQualityTests
from specialists.spatial_production.synthetic.test_mixture_ambiguity import MixtureAmbiguityTests
from specialists.spatial_production.synthetic.test_quality_error_audit import QualityErrorAuditTests
from specialists.spatial_production.synthetic.test_envelope_counterfactual import EnvelopeCounterfactualTests
from specialists.spatial_production.synthetic.test_paired_envelope_estimator_audit import PairedEnvelopeEstimatorAuditTests
from specialists.spatial_production.synthetic.test_baseline_training import BaselineTrainingTests
from specialists.spatial_production.synthetic.test_tiered_training import SpatialTieredTrainingTests
from specialists.spatial_production.synthetic.test_movement_evidence import MovementEvidenceTests
from specialists.spatial_production.synthetic.test_movement_calibration import MovementCalibrationTests
from specialists.spatial_production.synthetic.test_movement_transfer_evaluation import MovementTransferEvaluationTests
from specialists.spatial_production.synthetic.test_condition_aware_movement import ConditionAwareMovementTests
from specialists.spatial_production.test_human_dataset_contract import SpatialHumanDatasetContractTests

__all__ = ["SyntheticGeneratorTests", "BenchmarkCatalogTests",
           "StereoMeasurementTests", "SourceReferenceTests",
           "SourceDiagnosticsTests", "TemporalDiagnosticsTests",
           "FrequencyDependentPanTests", "ParameterSweepTests",
           "FeatureExtractionTests", "MeasurementQualityTests",
           "MixtureAmbiguityTests", "QualityErrorAuditTests", "EnvelopeCounterfactualTests",\n           "PairedEnvelopeEstimatorAuditTests",
           "BaselineTrainingTests", "SpatialHumanDatasetContractTests",
           "SpatialTieredTrainingTests", "MovementEvidenceTests",
           "MovementCalibrationTests", "MovementTransferEvaluationTests",
           "ConditionAwareMovementTests"]
