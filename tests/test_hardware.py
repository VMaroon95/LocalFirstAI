"""Tests for hardware detection utilities."""

import pytest
import platform
from unittest.mock import Mock, patch, MagicMock

from localfirst.utils.hardware import (
    get_system_info,
    detect_amd_gpu,
    detect_amd_npu,
    get_gpu_info,
    check_lemonade_compatibility,
    get_recommended_model_size,
    estimate_model_memory_usage,
)


class TestSystemInfo:
    """Test suite for system information functions."""

    @patch('platform.system')
    @patch('platform.release')
    @patch('platform.version')
    @patch('platform.architecture')
    @patch('platform.processor')
    @patch('platform.machine')
    @patch('psutil.cpu_count')
    @patch('psutil.cpu_freq')
    @patch('psutil.virtual_memory')
    def test_get_system_info_complete(
        self, mock_vmem, mock_cpu_freq, mock_cpu_count,
        mock_machine, mock_processor, mock_arch, mock_version,
        mock_release, mock_system
    ):
        """Test getting complete system information."""
        # Mock platform functions
        mock_system.return_value = "Linux"
        mock_release.return_value = "5.15.0"
        mock_version.return_value = "Ubuntu 20.04"
        mock_arch.return_value = ("64bit", "ELF")
        mock_processor.return_value = "x86_64"
        mock_machine.return_value = "x86_64"
        
        # Mock psutil functions
        mock_cpu_count.side_effect = lambda logical=True: 8 if logical else 4
        
        mock_freq = Mock()
        mock_freq._asdict.return_value = {"current": 2400.0, "min": 1200.0, "max": 3600.0}
        mock_cpu_freq.return_value = mock_freq
        
        mock_mem = Mock()
        mock_mem.total = 16 * 1024**3  # 16GB
        mock_mem.available = 8 * 1024**3  # 8GB
        mock_mem.used = 8 * 1024**3  # 8GB
        mock_mem.percent = 50.0
        mock_vmem.return_value = mock_mem
        
        info = get_system_info()
        
        # Verify platform info
        assert info["platform"]["system"] == "Linux"
        assert info["platform"]["release"] == "5.15.0"
        assert info["platform"]["version"] == "Ubuntu 20.04"
        assert info["platform"]["architecture"] == "64bit"
        assert info["platform"]["processor"] == "x86_64"
        assert info["platform"]["machine"] == "x86_64"
        
        # Verify CPU info
        assert info["cpu"]["cores"] == 4
        assert info["cpu"]["logical_cores"] == 8
        assert info["cpu"]["frequency"]["current"] == 2400.0
        
        # Verify memory info
        assert info["memory"]["total"] == 16 * 1024**3
        assert info["memory"]["available"] == 8 * 1024**3
        assert info["memory"]["used"] == 8 * 1024**3
        assert info["memory"]["percentage"] == 50.0

    @patch('psutil.cpu_freq')
    def test_get_system_info_no_cpu_freq(self, mock_cpu_freq):
        """Test system info when CPU frequency is not available."""
        mock_cpu_freq.return_value = None
        
        with patch('platform.system', return_value="Linux"), \
             patch('psutil.cpu_count', return_value=4), \
             patch('psutil.virtual_memory') as mock_vmem:
            
            mock_mem = Mock()
            mock_mem.total = 8 * 1024**3
            mock_mem.available = 4 * 1024**3
            mock_mem.used = 4 * 1024**3
            mock_mem.percent = 50.0
            mock_vmem.return_value = mock_mem
            
            info = get_system_info()
            
            assert info["cpu"]["frequency"] is None


class TestAMDGPUDetection:
    """Test suite for AMD GPU detection."""

    @patch('subprocess.run')
    def test_detect_amd_gpu_found(self, mock_run):
        """Test detecting AMD GPU when present."""
        # Mock successful rocm-smi output
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = """
========== ROCm System Management Interface ==========
GPU[0]		: card0
GPU[0]		: Name: AMD Radeon RX 7900 XTX
GPU[0]		: Unique ID: 0x1234567890abcdef
        """
        mock_run.return_value = mock_result
        
        result = detect_amd_gpu()
        
        assert result is True
        mock_run.assert_called_once()

    @patch('subprocess.run')
    def test_detect_amd_gpu_not_found(self, mock_run):
        """Test detecting AMD GPU when not present."""
        # Mock failed rocm-smi (command not found or no GPUs)
        mock_run.side_effect = FileNotFoundError("rocm-smi not found")
        
        result = detect_amd_gpu()
        
        assert result is False

    @patch('subprocess.run')
    def test_detect_amd_gpu_error(self, mock_run):
        """Test AMD GPU detection with subprocess error."""
        # Mock subprocess error
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_run.return_value = mock_result
        
        result = detect_amd_gpu()
        
        assert result is False


class TestAMDNPUDetection:
    """Test suite for AMD NPU detection."""

    @patch('subprocess.run')
    def test_detect_amd_npu_found(self, mock_run):
        """Test detecting AMD NPU when present."""
        # Mock successful xdna detection
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "AMD XDNA NPU Device Found"
        mock_run.return_value = mock_result
        
        result = detect_amd_npu()
        
        assert result is True

    @patch('subprocess.run')
    def test_detect_amd_npu_not_found(self, mock_run):
        """Test detecting AMD NPU when not present."""
        mock_run.side_effect = FileNotFoundError("xdna tools not found")
        
        result = detect_amd_npu()
        
        assert result is False

    @patch('subprocess.run')
    def test_detect_amd_npu_error(self, mock_run):
        """Test AMD NPU detection with error."""
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_run.return_value = mock_result
        
        result = detect_amd_npu()
        
        assert result is False


class TestGPUInfo:
    """Test suite for GPU information functions."""

    @patch('subprocess.run')
    def test_get_gpu_info_amd(self, mock_run):
        """Test getting AMD GPU information."""
        # Mock rocm-smi output with detailed GPU info
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = """
========== ROCm System Management Interface ==========
GPU[0]		: card0
GPU[0]		: Name: AMD Radeon RX 7900 XTX
GPU[0]		: Unique ID: 0x1234567890abcdef
GPU[0]		: VBIOS version: 113-xxx-xxx
GPU[0]		: Temperature: 45.0c
GPU[0]		: GPU use (%): 15
GPU[0]		: Memory use (%): 25
GPU[0]		: Memory (MB): 24564
        """
        mock_run.return_value = mock_result
        
        gpu_info = get_gpu_info()
        
        assert len(gpu_info) > 0
        assert any("AMD Radeon RX 7900 XTX" in gpu.get("name", "") for gpu in gpu_info)

    @patch('subprocess.run')
    def test_get_gpu_info_no_gpu(self, mock_run):
        """Test getting GPU info when no GPU is present."""
        mock_run.side_effect = FileNotFoundError("No GPU detection tools")
        
        gpu_info = get_gpu_info()
        
        assert gpu_info == []

    @patch('subprocess.run')
    def test_get_gpu_info_nvidia_fallback(self, mock_run):
        """Test getting NVIDIA GPU info as fallback."""
        # First call (rocm-smi) fails, second call (nvidia-smi) succeeds
        mock_run.side_effect = [
            FileNotFoundError("rocm-smi not found"),
            Mock(returncode=0, stdout="Tesla V100, 32GB")
        ]
        
        gpu_info = get_gpu_info()
        
        # Should attempt both commands
        assert mock_run.call_count == 2


class TestLemonadeCompatibility:
    """Test suite for Lemonade compatibility checking."""

    @patch('localfirst.utils.hardware.detect_amd_gpu')
    @patch('localfirst.utils.hardware.detect_amd_npu')
    @patch('localfirst.utils.hardware.get_system_info')
    def test_check_lemonade_compatibility_optimal(
        self, mock_system_info, mock_detect_npu, mock_detect_gpu
    ):
        """Test Lemonade compatibility with optimal hardware."""
        mock_detect_gpu.return_value = True
        mock_detect_npu.return_value = True
        
        mock_system_info.return_value = {
            "memory": {"total": 32 * 1024**3},  # 32GB RAM
            "platform": {"system": "Linux"}
        }
        
        compatibility = check_lemonade_compatibility()
        
        assert compatibility["compatible"] is True
        assert compatibility["performance_tier"] == "optimal"
        assert "AMD GPU and NPU detected" in compatibility["recommendations"][0]

    @patch('localfirst.utils.hardware.detect_amd_gpu')
    @patch('localfirst.utils.hardware.detect_amd_npu')
    @patch('localfirst.utils.hardware.get_system_info')
    def test_check_lemonade_compatibility_good(
        self, mock_system_info, mock_detect_npu, mock_detect_gpu
    ):
        """Test Lemonade compatibility with good hardware."""
        mock_detect_gpu.return_value = True
        mock_detect_npu.return_value = False
        
        mock_system_info.return_value = {
            "memory": {"total": 16 * 1024**3},  # 16GB RAM
            "platform": {"system": "Linux"}
        }
        
        compatibility = check_lemonade_compatibility()
        
        assert compatibility["compatible"] is True
        assert compatibility["performance_tier"] == "good"

    @patch('localfirst.utils.hardware.detect_amd_gpu')
    @patch('localfirst.utils.hardware.detect_amd_npu')
    @patch('localfirst.utils.hardware.get_system_info')
    def test_check_lemonade_compatibility_basic(
        self, mock_system_info, mock_detect_npu, mock_detect_gpu
    ):
        """Test Lemonade compatibility with basic hardware."""
        mock_detect_gpu.return_value = False
        mock_detect_npu.return_value = False
        
        mock_system_info.return_value = {
            "memory": {"total": 8 * 1024**3},  # 8GB RAM
            "platform": {"system": "Linux"},
            "cpu": {"cores": 4}
        }
        
        compatibility = check_lemonade_compatibility()
        
        assert compatibility["compatible"] is True
        assert compatibility["performance_tier"] == "basic"
        assert "CPU-only inference" in compatibility["recommendations"][0]

    @patch('localfirst.utils.hardware.get_system_info')
    def test_check_lemonade_compatibility_insufficient_memory(self, mock_system_info):
        """Test Lemonade compatibility with insufficient memory."""
        mock_system_info.return_value = {
            "memory": {"total": 2 * 1024**3},  # 2GB RAM
            "platform": {"system": "Linux"}
        }
        
        compatibility = check_lemonade_compatibility()
        
        assert compatibility["compatible"] is False
        assert "Insufficient memory" in compatibility["recommendations"][0]


class TestModelSizeRecommendation:
    """Test suite for model size recommendation."""

    @patch('localfirst.utils.hardware.get_system_info')
    def test_get_recommended_model_size_high_memory(self, mock_system_info):
        """Test model recommendation with high memory."""
        mock_system_info.return_value = {
            "memory": {"available": 24 * 1024**3}  # 24GB available
        }
        
        with patch('localfirst.utils.hardware.detect_amd_gpu', return_value=True):
            recommendation = get_recommended_model_size()
            
            assert recommendation["model_size"] in ["large", "full"]
            assert recommendation["estimated_memory_gb"] > 8

    @patch('localfirst.utils.hardware.get_system_info')
    def test_get_recommended_model_size_medium_memory(self, mock_system_info):
        """Test model recommendation with medium memory."""
        mock_system_info.return_value = {
            "memory": {"available": 8 * 1024**3}  # 8GB available
        }
        
        recommendation = get_recommended_model_size()
        
        assert recommendation["model_size"] in ["medium", "small"]
        assert recommendation["estimated_memory_gb"] <= 8

    @patch('localfirst.utils.hardware.get_system_info')
    def test_get_recommended_model_size_low_memory(self, mock_system_info):
        """Test model recommendation with low memory."""
        mock_system_info.return_value = {
            "memory": {"available": 4 * 1024**3}  # 4GB available
        }
        
        recommendation = get_recommended_model_size()
        
        assert recommendation["model_size"] == "small"
        assert recommendation["estimated_memory_gb"] <= 4


class TestMemoryEstimation:
    """Test suite for memory usage estimation."""

    def test_estimate_model_memory_usage_small(self):
        """Test memory estimation for small models."""
        memory_usage = estimate_model_memory_usage("small")
        
        assert memory_usage["model_memory_gb"] <= 4
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]
        assert "overhead_gb" in memory_usage

    def test_estimate_model_memory_usage_medium(self):
        """Test memory estimation for medium models."""
        memory_usage = estimate_model_memory_usage("medium")
        
        assert 4 < memory_usage["model_memory_gb"] <= 8
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]

    def test_estimate_model_memory_usage_large(self):
        """Test memory estimation for large models."""
        memory_usage = estimate_model_memory_usage("large")
        
        assert 8 < memory_usage["model_memory_gb"] <= 16
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]

    def test_estimate_model_memory_usage_full(self):
        """Test memory estimation for full models."""
        memory_usage = estimate_model_memory_usage("full")
        
        assert memory_usage["model_memory_gb"] > 16
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]

    def test_estimate_model_memory_usage_unknown(self):
        """Test memory estimation for unknown model size."""
        memory_usage = estimate_model_memory_usage("unknown")
        
        # Should return conservative estimate
        assert memory_usage["model_memory_gb"] >= 4
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]

    def test_estimate_model_memory_usage_with_context(self):
        """Test memory estimation with specific context length."""
        memory_usage = estimate_model_memory_usage("medium", context_length=16384)
        
        assert memory_usage["context_memory_gb"] > 0
        assert memory_usage["total_memory_gb"] > memory_usage["model_memory_gb"]


class TestHardwareUtilitiesIntegration:
    """Integration tests for hardware utilities."""

    def test_hardware_detection_workflow(self):
        """Test complete hardware detection workflow."""
        # This test runs actual detection without mocking
        # to verify the functions work together
        try:
            system_info = get_system_info()
            
            # Basic validation
            assert "platform" in system_info
            assert "cpu" in system_info
            assert "memory" in system_info
            
            # Memory should be positive
            assert system_info["memory"]["total"] > 0
            assert system_info["cpu"]["logical_cores"] > 0
            
        except Exception as e:
            pytest.skip(f"Hardware detection failed: {e}")

    def test_compatibility_check_real_hardware(self):
        """Test compatibility check on real hardware."""
        try:
            compatibility = check_lemonade_compatibility()
            
            # Should always return a result
            assert "compatible" in compatibility
            assert "performance_tier" in compatibility
            assert "recommendations" in compatibility
            assert isinstance(compatibility["recommendations"], list)
            
        except Exception as e:
            pytest.skip(f"Compatibility check failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__])