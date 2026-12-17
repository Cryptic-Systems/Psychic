"""Expose specialist synthetic tests to the repository's Python CI discovery."""
from specialists.spatial_production.synthetic.test_generator import SyntheticGeneratorTests
from specialists.spatial_production.synthetic.test_benchmark import BenchmarkCatalogTests
from specialists.spatial_production.synthetic.test_dsp_measurements import StereoMeasurementTests

__all__ = ["SyntheticGeneratorTests", "BenchmarkCatalogTests", "StereoMeasurementTests"]
