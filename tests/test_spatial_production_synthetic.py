"""Expose specialist synthetic tests to repository Python CI discovery."""
from specialists.spatial_production.synthetic.test_generator import SyntheticGeneratorTests
from specialists.spatial_production.synthetic.test_benchmark import BenchmarkCatalogTests
from specialists.spatial_production.synthetic.test_dsp_measurements import StereoMeasurementTests
from specialists.spatial_production.synthetic.test_source_references import SourceReferenceTests\nfrom specialists.spatial_production.synthetic.test_source_diagnostics import SourceDiagnosticsTests

__all__ = ["SyntheticGeneratorTests", "BenchmarkCatalogTests",
           "StereoMeasurementTests", "SourceReferenceTests", "SourceDiagnosticsTests"]
