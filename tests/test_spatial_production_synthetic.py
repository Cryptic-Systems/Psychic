"""Expose specialist synthetic tests to the repository's Python CI discovery."""
from specialists.spatial_production.synthetic.test_generator import SyntheticGeneratorTests
from specialists.spatial_production.synthetic.test_benchmark import BenchmarkCatalogTests

__all__ = ["SyntheticGeneratorTests", "BenchmarkCatalogTests"]
