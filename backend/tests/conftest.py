from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def old_log_path() -> Path:
    """Old firmware log: attitude, altitude, no battery/GPS/IMU status topics."""
    return FIXTURES / "sample.ulg"


@pytest.fixture(scope="session")
def sitl_log_path() -> Path:
    """PX4 1.13 SITL log: has battery, GPS (int x1e7) and vehicle_imu_status."""
    return FIXTURES / "sample_logging_tagged_and_default_params.ulg"
