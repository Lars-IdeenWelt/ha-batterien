import pytest
@pytest.fixture(name="mock_bluetooth_adapters")
def _no_bt():  # passt nicht zur installierten habluetooth-Version, hier nicht gebraucht
    yield
