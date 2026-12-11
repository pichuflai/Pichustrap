import unittest

from s4mi_fflags.services.refresh_policy import (
    IDLE_REFRESH_INTERVAL_MS, SOBER_RUNNING_REFRESH_INTERVAL_MS,
    MINIMIZED_REFRESH_INTERVAL_MS, MAX_ERROR_BACKOFF_MS, refresh_interval_ms,
    resource_aware_refresh_interval_ms,
)

class RefreshPolicyTests(unittest.TestCase):
    def test_idle_interval_is_conservative(self):
        self.assertEqual(refresh_interval_ms([]), IDLE_REFRESH_INTERVAL_MS)
        self.assertEqual(refresh_interval_ms(None), IDLE_REFRESH_INTERVAL_MS)

    def test_running_sober_reduces_refresh_frequency(self):
        self.assertEqual(refresh_interval_ms([1234]), SOBER_RUNNING_REFRESH_INTERVAL_MS)
        self.assertGreater(SOBER_RUNNING_REFRESH_INTERVAL_MS, IDLE_REFRESH_INTERVAL_MS)

    def test_malformed_data_falls_back_to_idle(self):
        self.assertEqual(refresh_interval_ms("1234"), IDLE_REFRESH_INTERVAL_MS)
        self.assertEqual(refresh_interval_ms(1234), IDLE_REFRESH_INTERVAL_MS)

    def test_minimized_window_backs_off(self):
        self.assertEqual(refresh_interval_ms([], minimized=True), MINIMIZED_REFRESH_INTERVAL_MS)
        self.assertGreater(MINIMIZED_REFRESH_INTERVAL_MS, IDLE_REFRESH_INTERVAL_MS)

    def test_errors_use_capped_exponential_backoff(self):
        self.assertEqual(refresh_interval_ms([], consecutive_errors=1), IDLE_REFRESH_INTERVAL_MS * 2)
        self.assertEqual(refresh_interval_ms([], consecutive_errors=2), IDLE_REFRESH_INTERVAL_MS * 4)
        self.assertEqual(refresh_interval_ms([], consecutive_errors=99), MAX_ERROR_BACKOFF_MS)

    def test_invalid_error_count_is_ignored(self):
        self.assertEqual(refresh_interval_ms([], consecutive_errors=True), IDLE_REFRESH_INTERVAL_MS)

    def test_policy_has_no_busy_loop_interval(self):
        for interval in (IDLE_REFRESH_INTERVAL_MS, SOBER_RUNNING_REFRESH_INTERVAL_MS, MINIMIZED_REFRESH_INTERVAL_MS):
            self.assertGreaterEqual(interval, 10_000)

if __name__ == "__main__":
    unittest.main()


class ResourceAwareRefreshPolicyTests(unittest.TestCase):
    def test_idle_cadence_is_unchanged(self):
        self.assertEqual(resource_aware_refresh_interval_ms([], ram_total_mb=2048, cpu_count=2), IDLE_REFRESH_INTERVAL_MS)

    def test_low_resource_machine_backs_off_during_sober(self):
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=2048, cpu_count=2), 60_000)

    def test_moderate_machine_uses_intermediate_cadence(self):
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=6144, cpu_count=4), 50_000)

    def test_capable_or_unknown_hardware_keeps_existing_cadence(self):
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=16384, cpu_count=8), SOBER_RUNNING_REFRESH_INTERVAL_MS)
        self.assertEqual(resource_aware_refresh_interval_ms([123]), SOBER_RUNNING_REFRESH_INTERVAL_MS)

    def test_minimized_and_error_backoff_remain_bounded(self):
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=2048, minimized=True), MINIMIZED_REFRESH_INTERVAL_MS)
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=2048, consecutive_errors=9), MAX_ERROR_BACKOFF_MS)

    def test_boolean_hardware_values_are_not_treated_as_measurements(self):
        self.assertEqual(resource_aware_refresh_interval_ms([123], ram_total_mb=True, cpu_count=True), SOBER_RUNNING_REFRESH_INTERVAL_MS)
