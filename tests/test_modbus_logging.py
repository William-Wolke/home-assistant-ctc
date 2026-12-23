"""Tests for Modbus response diagnostics."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_NAME = "_ctc_logging_test_package"
package = types.ModuleType(PACKAGE_NAME)
package.__path__ = [str(ROOT / "custom_components/ctc_heat_pump")]
sys.modules[PACKAGE_NAME] = package


def load_module(name: str, relative_path: str):
    """Load a standalone integration module without Home Assistant installed."""
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {relative_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


load_module(f"{PACKAGE_NAME}.const", "custom_components/ctc_heat_pump/const.py")
modbus = load_module(
    f"{PACKAGE_NAME}.modbus",
    "custom_components/ctc_heat_pump/modbus.py",
)


class FakeSocket:
    """Socket returning a prebuilt Modbus response."""

    def __init__(self, response: bytes) -> None:
        self.response = bytearray(response)

    def settimeout(self, _timeout: int) -> None:
        pass

    def sendall(self, _data: bytes) -> None:
        pass

    def recv(self, size: int) -> bytes:
        chunk = self.response[:size]
        del self.response[:size]
        return bytes(chunk)

    def close(self) -> None:
        pass


class ModbusLoggingTest(unittest.TestCase):
    def make_client(self, transaction_id: int = 1) -> modbus.CtcModbusClient:
        client = modbus.CtcModbusClient("heat-pump", 502, 1)
        client._transaction_id = transaction_id - 1
        return client

    def test_valid_response_logs_header_and_payload_at_debug(self) -> None:
        # Header (transaction 1, protocol 0, length 6, unit 1) and FC6 payload.
        response = bytes.fromhex("00 01 00 00 00 06 01 06 04 4c 00 02")
        client = self.make_client()
        client._socket = FakeSocket(response)

        with self.assertLogs(modbus._LOGGER, level="DEBUG") as captured:
            self.assertEqual(
                client._request(0x06, bytes.fromhex("04 4c 00 02")),
                bytes.fromhex("04 4c 00 02"),
            )

        output = "\n".join(captured.output)
        self.assertIn("raw_header=00 01 00 00 00 06 01", output)
        self.assertIn("raw_pdu=06 04 4c 00 02", output)

    def test_invalid_header_logs_expected_and_received_values(self) -> None:
        # Response transaction id is 2 while this request expects 1.
        response = bytes.fromhex("00 02 00 00 00 06 01 06 04 4c 00 02")
        client = self.make_client()
        client._socket = FakeSocket(response)

        with self.assertLogs(modbus._LOGGER, level="WARNING") as captured:
            with self.assertRaisesRegex(
                modbus.CtcModbusError,
                "Invalid Modbus/TCP response header",
            ):
                client._request(0x06, bytes.fromhex("04 4c 00 02"))

        output = "\n".join(captured.output)
        self.assertIn("request_transaction_id=1", output)
        self.assertIn("response_transaction_id=2", output)
        self.assertIn("expected_protocol_id=0 response_protocol_id=0", output)
        self.assertIn("raw_header=00 02 00 00 00 06 01", output)

    def test_invalid_protocol_id_is_logged(self) -> None:
        # Protocol id is 1 while Modbus/TCP requires 0.
        response = bytes.fromhex("00 01 00 01 00 06 01 06 04 4c 00 02")
        client = self.make_client()
        client._socket = FakeSocket(response)

        with self.assertLogs(modbus._LOGGER, level="WARNING") as captured:
            with self.assertRaisesRegex(
                modbus.CtcModbusError,
                "Invalid Modbus/TCP response header",
            ):
                client._request(0x06, bytes.fromhex("04 4c 00 02"))

        output = "\n".join(captured.output)
        self.assertIn("request_transaction_id=1", output)
        self.assertIn("response_transaction_id=1", output)
        self.assertIn("expected_protocol_id=0 response_protocol_id=1", output)
        self.assertIn("raw_header=00 01 00 01 00 06 01", output)


if __name__ == "__main__":
    unittest.main()
